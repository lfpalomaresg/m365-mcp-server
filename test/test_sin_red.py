"""Bot sin red: espera creciente en el sondeo y log de consola acotado (sin red real)."""
import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import telegram_bot as bot  # noqa: E402


class Parar(BaseException):
    """Corta el bucle infinito de main() sin que lo capture su `except Exception`."""


def esperas_de_main(respuestas):
    """Ejecuta main() con esas respuestas de getUpdates y devuelve los time.sleep pedidos."""
    esperas = []
    with mock.patch.object(bot, "make_request", side_effect=list(respuestas) + [Parar()]), \
            mock.patch.object(bot.time, "sleep", side_effect=esperas.append), \
            mock.patch.object(bot, "log"), \
            mock.patch.object(bot, "load_state"), \
            mock.patch.object(bot, "load_taxonomy"), \
            mock.patch.object(bot, "load_folder_cache"), \
            mock.patch.object(bot, "LLM_ENABLED", False), \
            mock.patch.object(bot, "AUTO_CLASSIFY_SECONDS", 0), \
            mock.patch.object(bot, "check_important_unread", return_value=[]):
        try:
            bot.main()
        except Parar:
            pass
    return esperas


class EsperaSinRedTest(unittest.TestCase):
    def test_cada_fallo_seguido_espera_mas_hasta_el_tope(self):
        esperas = esperas_de_main([None] * 12)
        self.assertEqual(len(esperas), 12)
        self.assertGreaterEqual(esperas[0], 1)
        self.assertEqual(esperas, sorted(esperas))
        self.assertGreater(esperas[3], esperas[0])
        self.assertEqual(esperas[-1], 60)

    def test_error_http_tambien_espera(self):
        esperas = esperas_de_main([{"_error": "http_502"}] * 3)
        self.assertEqual(len(esperas), 3)
        self.assertGreater(esperas[2], esperas[0])

    def test_al_volver_la_red_la_espera_empieza_de_cero(self):
        ok = {"ok": True, "result": []}
        esperas = esperas_de_main([None, None, None, None, ok, None])
        self.assertEqual(esperas[4], 1)
        self.assertEqual(esperas[5], esperas[0])

    def test_una_excepcion_repetida_tambien_crece(self):
        esperas = esperas_de_main([ValueError("x")] * 8)
        self.assertEqual(len(esperas), 8)
        self.assertEqual(esperas[-1], 60)

    def test_una_actualizacion_malformada_repetida_tambien_crece(self):
        esperas = esperas_de_main([{"ok": True, "result": [{}]}] * 8)
        self.assertEqual(esperas[-1], 60)


class LogDeConsolaTest(unittest.TestCase):
    def _log_en(self, salida, ruta_log):
        with mock.patch.object(bot, "LOG_FILE", ruta_log), redirect_stdout(salida):
            bot.log("hola")

    def test_salida_a_fichero_no_duplica_bot_log(self):
        # launchd redirige stdout a un fichero que nadie rota (2,8 GB el 23/12/2026)
        with tempfile.TemporaryDirectory() as d:
            ruta = os.path.join(d, "bot.log")
            with open(os.path.join(d, "stdout.log"), "w+", encoding="utf-8") as salida:
                self._log_en(salida, ruta)
                salida.seek(0)
                self.assertEqual(salida.read(), "")
            with open(ruta, encoding="utf-8") as f:
                self.assertIn("hola", f.read())

    def test_consola_sigue_mostrando_el_log(self):
        with tempfile.TemporaryDirectory() as d:
            salida = io.StringIO()
            self._log_en(salida, os.path.join(d, "bot.log"))
            self.assertIn("hola", salida.getvalue())

    def test_si_bot_log_no_se_puede_escribir_sale_por_stdout(self):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "stdout.log"), "w+", encoding="utf-8") as salida:
                self._log_en(salida, d)  # un directorio no se puede abrir como log
                salida.seek(0)
                self.assertIn("hola", salida.read())

    def test_el_respaldo_por_stdout_tambien_tiene_tope(self):
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(bot, "LOG_MAX_BYTES", 300), \
                mock.patch.object(bot, "_tope_avisado", False):
            with open(os.path.join(d, "stdout.log"), "a+", encoding="utf-8") as salida:
                for _ in range(100):
                    self._log_en(salida, d)
                    salida.flush()
                salida.seek(0)
                texto = salida.read()
                self.assertLessEqual(len(texto.encode()), 300)  # ni la última línea ni el aviso lo pasan
                self.assertIn("hola", texto)
                self.assertEqual(texto.count("tope del respaldo"), 1)

    def test_el_tope_cuenta_lo_pendiente_de_volcar(self):
        # sin PYTHONUNBUFFERED, print() deja la línea en memoria y fstat no la ve
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(bot, "LOG_MAX_BYTES", 300), \
                mock.patch.object(bot, "_tope_avisado", False):
            ruta = os.path.join(d, "stdout.log")
            with open(ruta, "a", encoding="utf-8") as salida:
                for _ in range(100):
                    self._log_en(salida, d)
            self.assertLessEqual(os.path.getsize(ruta), 300)

    def test_no_rota_una_carpeta(self):
        # En Linux una carpeta ocupa 4096 bytes: con un tope menor se renombraba como si fuera el log
        with tempfile.TemporaryDirectory() as d:
            ruta = os.path.join(d, "bot.log")
            os.mkdir(ruta)
            with mock.patch.object(bot, "LOG_FILE", ruta):
                bot._rotar_log(si_supera=1)
            self.assertTrue(os.path.isdir(ruta))
            self.assertFalse(os.path.exists(ruta + ".1"))

    def test_reiniciar_con_el_respaldo_lleno_no_lo_hace_crecer(self):
        # KeepAlive relanza el bot: cada arranque estrena _tope_avisado
        with tempfile.TemporaryDirectory() as d, mock.patch.object(bot, "LOG_MAX_BYTES", 300):
            ruta = os.path.join(d, "stdout.log")
            for _ in range(20):
                with mock.patch.object(bot, "_tope_avisado", False), \
                        open(ruta, "a", encoding="utf-8") as salida:
                    for _ in range(10):
                        self._log_en(salida, d)
            self.assertLessEqual(os.path.getsize(ruta), 300)

    def test_un_stdout_roto_no_tumba_el_bot(self):
        # disco lleno: ni bot.log ni stdout admiten nada, y log() se llama desde el `except` del bucle
        class Roto(io.StringIO):
            def write(self, *_):
                raise OSError(28, "No space left on device")
        with tempfile.TemporaryDirectory() as d:
            self._log_en(Roto(), d)

    def test_si_no_se_puede_rotar_bot_log_no_crece(self):
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(bot, "LOG_MAX_BYTES", 300), \
                mock.patch.object(bot.os, "replace", side_effect=PermissionError("sin permiso")):
            ruta = os.path.join(d, "bot.log")
            consola = io.StringIO()
            for _ in range(40):
                self._log_en(consola, ruta)
            self.assertLessEqual(os.path.getsize(ruta), 300)
            self.assertEqual(consola.getvalue().count("hola"), 40)

    def test_bot_log_tampoco_pasa_del_tope(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(bot, "LOG_MAX_BYTES", 300):
            ruta = os.path.join(d, "bot.log")
            for i in range(40):
                with mock.patch.object(bot, "LOG_FILE", ruta), redirect_stdout(io.StringIO()):
                    bot.log("ñ" * (i * 20))  # hasta 1,5 KB: una sola línea ya no cabe
                self.assertLessEqual(os.path.getsize(ruta), 300)


if __name__ == "__main__":
    unittest.main()
