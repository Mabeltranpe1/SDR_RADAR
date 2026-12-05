// Tono sin modular (portadora continua) en 2,4 GHz con un nRF24L01(+) y un ESP32-S3.
//
// El nRF24 tiene un modo de prueba ("constant carrier") en el que su oscilador
// emite una sola frecuencia pura, sin datos. En el espectro del SDR se ve como
// una raya delgada. Frecuencia: f = 2400 MHz + canal (en MHz).
//
// Comandos por el monitor serie (115200 baudios, terminar con Enter):
//   c50   -> canal 50 (2450 MHz). Acepta 0..83 (banda ISM 2400-2483 MHz)
//   p0..p3-> potencia: p0=-18 dBm, p1=-12, p2=-6, p3=0 dBm
//   o     -> apagar / encender el tono (sirve para confirmar cuál raya es la tuya)
//   b     -> modo parpadeo: 1 s encendido, 1 s apagado (o para salir)
//   ?     -> estado actual

#include <Arduino.h>
#include <SPI.h>
#include <RF24.h>

#ifndef CANAL_INICIAL
#define CANAL_INICIAL 50
#endif

// ---- Pines ESP32-S3 (bus SPI "FSPI" por defecto) ----
constexpr int PIN_SCK  = 12;
constexpr int PIN_MISO = 13;
constexpr int PIN_MOSI = 11;
constexpr int PIN_CSN  = 10;
constexpr int PIN_CE   = 9;

// SPI a 2 MHz (el valor por defecto, 10 MHz, falla con cables de protoboard)
RF24 radio(PIN_CE, PIN_CSN, 2000000);

uint8_t canal = CANAL_INICIAL;
uint8_t nivel = 0;            // 0 = mínima potencia (-18 dBm): el SDR estará cerca
bool encendido = false;
bool parpadeo = false;
uint32_t t_ultimo = 0;

const char* NOMBRE_NIVEL[] = {"-18 dBm", "-12 dBm", "-6 dBm", "0 dBm"};

void tonoOn() {
  radio.startConstCarrier((rf24_pa_dbm_e)nivel, canal);
  encendido = true;
}

void tonoOff() {
  radio.stopConstCarrier();
  encendido = false;
}

void estado() {
  Serial.printf("Canal %u -> %u MHz | potencia %s | tono %s%s\n",
                canal, 2400u + canal, NOMBRE_NIVEL[nivel],
                encendido ? "ENCENDIDO" : "apagado",
                parpadeo ? " (parpadeo 1 s)" : "");
}

// Lee un registro del nRF24 "a mano" por SPI, sin la librería.
uint8_t leerRegistro(uint8_t reg) {
  SPI.beginTransaction(SPISettings(1000000, MSBFIRST, SPI_MODE0));
  digitalWrite(PIN_CSN, LOW);
  SPI.transfer(reg & 0x1F);           // comando R_REGISTER
  uint8_t v = SPI.transfer(0xFF);
  digitalWrite(PIN_CSN, HIGH);
  SPI.endTransaction();
  return v;
}

// Interpreta lo que devuelve el chip para saber qué cable revisar.
void diagnostico() {
  pinMode(PIN_CSN, OUTPUT);
  digitalWrite(PIN_CSN, HIGH);
  uint8_t cfg = leerRegistro(0x00);   // CONFIG: tras encender vale 0x08
  uint8_t ch  = leerRegistro(0x05);   // RF_CH:  tras encender vale 0x02
  uint8_t aw  = leerRegistro(0x03);   // SETUP_AW: tras encender vale 0x03
  Serial.printf("  Diagnóstico: CONFIG=0x%02X RF_CH=0x%02X SETUP_AW=0x%02X\n", cfg, ch, aw);
  if (cfg == 0x00 && ch == 0x00 && aw == 0x00)
    Serial.println("  -> Todo 0x00: el módulo no tiene alimentación, o MISO está a GND / desconectado. Revisa VCC(3V3), GND y MISO (GPIO 13).");
  else if (cfg == 0xFF && ch == 0xFF && aw == 0xFF)
    Serial.println("  -> Todo 0xFF: MISO no llega al ESP32 o CSN no baja. Revisa MISO (GPIO 13) y CSN (GPIO 10).");
  else if ((aw & 0x03) != 0)
    Serial.println("  -> Los valores son razonables: el SPI funciona. Revisa CE (GPIO 9) o la alimentación (capacitor).");
  else
    Serial.println("  -> Valores al azar: contacto flojo, MOSI/SCK cruzados o cables largos. Revisa MOSI (GPIO 11) y SCK (GPIO 12).");
}

void setup() {
  Serial.begin(115200);
  delay(1500);
  Serial.println("\n=== Tono 2,4 GHz con nRF24 ===");

  SPI.begin(PIN_SCK, PIN_MISO, PIN_MOSI, PIN_CSN);
  while (!radio.begin(&SPI)) {
    Serial.println("ERROR: el nRF24 no responde. Revisa cableado, 3,3 V y el capacitor.");
    diagnostico();
    delay(2000);            // reintenta solo: puedes mover cables mientras miras el monitor
  }
  Serial.printf("nRF24 detectado (%s)\n", radio.isPVariant() ? "nRF24L01+" : "nRF24L01 / clon");
  radio.setAutoAck(false);
  radio.setRetries(0, 0);

  tonoOn();
  estado();
  Serial.println("Comandos: c<canal>  p<0-3>  o  b  ?");
}

void procesarComando(String s) {
  s.trim();
  if (s.length() == 0) return;
  char k = s.charAt(0);
  if (k == 'c') {
    int n = s.substring(1).toInt();
    if (n < 0 || n > 83) { Serial.println("Canal fuera de 0..83"); return; }
    canal = n;
    if (encendido) { tonoOff(); tonoOn(); }
  } else if (k == 'p') {
    int n = s.substring(1).toInt();
    if (n < 0 || n > 3) { Serial.println("Potencia: p0..p3"); return; }
    nivel = n;
    if (encendido) { tonoOff(); tonoOn(); }
  } else if (k == 'o') {
    parpadeo = false;
    if (encendido) tonoOff(); else tonoOn();
  } else if (k == 'b') {
    parpadeo = true;
    t_ultimo = millis();
  } else if (k != '?') {
    Serial.println("Comando no reconocido");
  }
  estado();
}

void loop() {
  if (Serial.available()) procesarComando(Serial.readStringUntil('\n'));

  if (parpadeo && millis() - t_ultimo >= 1000) {
    t_ultimo = millis();
    if (encendido) tonoOff(); else tonoOn();
  }
}
