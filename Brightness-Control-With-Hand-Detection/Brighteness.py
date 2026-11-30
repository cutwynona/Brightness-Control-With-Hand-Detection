"""
Kontrol Kecerahan Layar dengan Gestur Tangan (pengembangan UAS)
===========================================================================
Dikembangkan dari Brighteness.py (UTS). Cocok dipakai saat tangan kotor
(memasak, bengkel, dll) karena tidak perlu menyentuh laptop sama sekali.

Gestur (lihat README.md untuk penjelasan lengkap):
  STANDBY   : program memantau kamera dengan beban ringan (FPS rendah).
              Telapak terbuka 1 detik  -> layar menyala + mode AKTIF.
  AKTIF     : cubit/renggangkan ibu jari dan telunjuk = atur kecerahan.
              Kepalan (semua tangan) 1,5 detik -> TERKUNCI.
              Tangan hilang 10 detik           -> STANDBY.
  TERKUNCI  : nilai dikunci, gerakan tidak diproses.
              Telapak terbuka 1 detik -> AKTIF lagi.

Tombol (jika jendela tampil): C = kalibrasi, Q / ESC = keluar.
"""

import argparse
import ctypes
import json
import os
import sys
import threading
import time

import cv2
import numpy as np
import mediapipe as mp

try:
    import screen_brightness_control as sbc
except Exception:  # pragma: no cover
    sbc = None

# ----------------------------------------------------------------------
# KONFIGURASI (silakan diubah-ubah saat uji coba)
# ----------------------------------------------------------------------
INDEKS_KAMERA = 0

FPS_AKTIF = 0            # 0 = secepat mungkin
FPS_TERKUNCI = 10
FPS_STANDBY = 5          # hemat daya saat menunggu gestur bangun

DURASI_BANGUN = 1.0      # detik menahan telapak terbuka
DURASI_KUNCI = 1.5       # detik menahan kepalan
WAKTU_HILANG = 10.0      # detik tanpa tangan -> STANDBY
MATIKAN_LAYAR_SAAT_STANDBY = False

LANGKAH_MIN = 2          # perubahan minimum (%) sebelum dikirim ke sistem
TOLERANSI_PICKUP = 10.0  # jari harus "cocok" dengan nilai sekarang (%)
LEPAS_SETELAH = 0.5      # detik tangan hilang -> harus cocokkan ulang

# Filter One Euro (penghalus)
EURO_MIN_CUTOFF = 1.0
EURO_BETA = 0.05

# Kalibrasi
JEDA_KAL = 3.0           # detik persiapan sebelum mengukur
UKUR_KAL = 1.5           # detik pengukuran
RASIO_MIN_DEFAULT = 0.12
RASIO_MAKS_DEFAULT = 1.00

BUNYI_FEEDBACK = True    # bunyi bip saat mode berubah (berguna tanpa jendela)

FOLDER = os.path.dirname(os.path.abspath(__file__))
MODEL = os.path.join(FOLDER, "hand_landmarker.task")
FILE_KALIBRASI = os.path.join(FOLDER, "kalibrasi.json")

STANDBY, AKTIF, TERKUNCI, KALIBRASI = (
    "STANDBY", "AKTIF", "TERKUNCI", "KALIBRASI"
)

KONEKSI = [
    (0, 1), (1, 2), (2, 3), (3, 4),
    (0, 5), (5, 6), (6, 7), (7, 8),
    (5, 9), (9, 10), (10, 11), (11, 12),
    (9, 13), (13, 14), (14, 15), (15, 16),
    (13, 17), (17, 18), (18, 19), (19, 20),
    (0, 17),
]

# pasangan (ujung, sendi PIP, pangkal MCP) untuk 4 jari selain ibu jari
JARI = [(8, 6, 5), (12, 10, 9), (16, 14, 13), (20, 18, 17)]

ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001
ES_DISPLAY_REQUIRED = 0x00000002
ADA_WINDOWS = sys.platform == "win32"


# ----------------------------------------------------------------------
# FUNGSI SISTEM (Windows)
# ----------------------------------------------------------------------
def cegah_sleep(aktif=True):
    """Cegah laptop Sleep (layar tetap boleh mati)."""
    if not ADA_WINDOWS:
        return
    bendera = ES_CONTINUOUS | (ES_SYSTEM_REQUIRED if aktif else 0)
    ctypes.windll.kernel32.SetThreadExecutionState(bendera)


def bangunkan_layar():
    """Nyalakan layar yang sedang mati (laptop tidak Sleep)."""
    if not ADA_WINDOWS:
        return
    try:
        ctypes.windll.kernel32.SetThreadExecutionState(ES_DISPLAY_REQUIRED)
        mouse_event = ctypes.windll.user32.mouse_event
        mouse_event(0x0001, 1, 1, 0, 0)      # geser 1 piksel
        mouse_event(0x0001, -1, -1, 0, 0)    # kembalikan
    except Exception as e:
        print("Gagal membangunkan layar:", e)


def matikan_layar():
    """Matikan layar (tanpa Sleep)."""
    if not ADA_WINDOWS:
        return
    try:
        ctypes.windll.user32.SendMessageW(
            0xFFFF, 0x0112, 0xF170, 2
        )
    except Exception as e:
        print("Gagal mematikan layar:", e)


def bunyi(nada):
    """Bip pendek di thread terpisah supaya tidak menahan program."""
    if not (BUNYI_FEEDBACK and ADA_WINDOWS):
        return

    def _bip():
        try:
            import winsound
            winsound.Beep(nada, 90)
        except Exception:
            pass

    threading.Thread(target=_bip, daemon=True).start()


# ----------------------------------------------------------------------
# KECERAHAN
# ----------------------------------------------------------------------
def baca_kecerahan():
    try:
        return float(sbc.get_brightness()[0])
    except Exception:
        return 50.0


def atur_kecerahan(nilai):
    sbc.set_brightness(int(nilai))


class PengirimAsinkron:
    """Kirim nilai ke sistem di thread lain (sbc bisa lambat)."""

    def __init__(self, fungsi):
        self.fungsi = fungsi
        self._nilai = None
        self._kunci = threading.Lock()
        self._ev = threading.Event()
        threading.Thread(target=self._loop, daemon=True).start()

    def kirim(self, nilai):
        with self._kunci:
            self._nilai = nilai
        self._ev.set()

    def _loop(self):
        while True:
            self._ev.wait()
            self._ev.clear()
            with self._kunci:
                nilai = self._nilai
            try:
                self.fungsi(nilai)
            except Exception as e:
                print("Gagal mengatur nilai:", e)


# ----------------------------------------------------------------------
# FILTER ONE EURO
# ----------------------------------------------------------------------
class OneEuro:
    """Stabil saat tangan diam, tetap responsif saat tangan bergerak."""

    def __init__(self, min_cutoff=EURO_MIN_CUTOFF, beta=EURO_BETA,
                 d_cutoff=1.0):
        self.min_cutoff = min_cutoff
        self.beta = beta
        self.d_cutoff = d_cutoff
        self.reset()

    def reset(self):
        self.t_prev = None
        self.x_prev = 0.0
        self.dx_prev = 0.0

    @staticmethod
    def _alpha(cutoff, dt):
        tau = 1.0 / (2.0 * np.pi * cutoff)
        return 1.0 / (1.0 + tau / dt)

    def __call__(self, x, t):
        if self.t_prev is None:
            self.t_prev, self.x_prev, self.dx_prev = t, x, 0.0
            return x
        dt = max(t - self.t_prev, 1e-3)
        dx = (x - self.x_prev) / dt
        a_d = self._alpha(self.d_cutoff, dt)
        dx_hat = a_d * dx + (1 - a_d) * self.dx_prev
        cutoff = self.min_cutoff + self.beta * abs(dx_hat)
        a = self._alpha(cutoff, dt)
        x_hat = a * x + (1 - a) * self.x_prev
        self.t_prev, self.x_prev, self.dx_prev = t, x_hat, dx_hat
        return x_hat


# ----------------------------------------------------------------------
# GEOMETRI TANGAN
# ----------------------------------------------------------------------
def jarak(a, b):
    return float(np.linalg.norm(np.asarray(a, float) - np.asarray(b, float)))


def ukuran_tangan(pts):
    """Panjang pergelangan -> pangkal jari tengah (patokan skala tangan)."""
    return jarak(pts[0], pts[9])


def rasio_jari(pts):
    """Jarak ibu jari-telunjuk dibagi ukuran tangan.

    Berbeda dengan versi UTS (piksel mentah), nilai ini tidak berubah
    ketika tangan didekatkan / dijauhkan dari kamera.
    """
    u = ukuran_tangan(pts)
    if u < 1.0:
        return None
    return jarak(pts[4], pts[8]) / u


def jari_terbuka(pts):
    """List 4 boolean: telunjuk, tengah, manis, kelingking terbuka?"""
    hasil = []
    for ujung, pip, _ in JARI:
        hasil.append(jarak(pts[ujung], pts[0]) > jarak(pts[pip], pts[0]) * 1.1)
    return hasil


def telapak_terbuka(pts):
    return all(jari_terbuka(pts))


def kepalan(pts):
    """Semua ujung jari berada lebih dekat ke pergelangan daripada
    pangkal jarinya (jari tertekuk ke telapak)."""
    for ujung, _, mcp in JARI:
        if jarak(pts[ujung], pts[0]) >= jarak(pts[mcp], pts[0]):
            return False
    return True


def rasio_ke_persen(rasio, kal):
    lo, hi = kal["rasio_min"], kal["rasio_maks"]
    return float(np.clip((rasio - lo) / (hi - lo), 0.0, 1.0)) * 100.0


# ----------------------------------------------------------------------
# KALIBRASI
# ----------------------------------------------------------------------
def muat_kalibrasi():
    data = {"rasio_min": RASIO_MIN_DEFAULT, "rasio_maks": RASIO_MAKS_DEFAULT}
    try:
        with open(FILE_KALIBRASI, "r", encoding="utf-8") as f:
            baca = json.load(f)
        if baca["rasio_maks"] - baca["rasio_min"] >= 0.25:
            data = {
                "rasio_min": float(baca["rasio_min"]),
                "rasio_maks": float(baca["rasio_maks"]),
            }
    except Exception:
        pass
    return data


def simpan_kalibrasi(data):
    try:
        with open(FILE_KALIBRASI, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
    except Exception as e:
        print("Gagal menyimpan kalibrasi:", e)


class Kalibrasi:
    TEKS = [
        "Rapatkan ibu jari dan telunjuk",
        "Renggangkan ibu jari dan telunjuk selebar mungkin",
    ]

    def __init__(self, now):
        self.langkah = 0
        self.t0 = now
        self.sampel = []
        self.nilai = [None, None]
        self.selesai = False

    def perbarui(self, rasio, now):
        dt = now - self.t0
        if dt < JEDA_KAL:
            return
        if rasio is not None:
            self.sampel.append(rasio)
        if dt >= JEDA_KAL + UKUR_KAL:
            if self.sampel:
                self.nilai[self.langkah] = float(np.median(self.sampel))
            self.langkah += 1
            self.t0 = now
            self.sampel = []
            if self.langkah >= 2:
                self.selesai = True

    def teks(self, now):
        if self.selesai:
            return "Selesai"
        dt = now - self.t0
        if dt < JEDA_KAL:
            return f"{self.TEKS[self.langkah]} ... {JEDA_KAL - dt:.0f}"
        return f"TAHAN! {self.TEKS[self.langkah]}"


# ----------------------------------------------------------------------
# PENGENDALI KECERAHAN
# ----------------------------------------------------------------------
class Kendali:
    """Mode "pickup": kontrol baru aktif setelah jari dicocokkan dengan
    nilai saat ini, sehingga layar tidak meloncat tiba-tiba."""

    def __init__(self, nama, pembaca, kirim):
        self.nama = nama
        self.pembaca = pembaca
        self.kirim = kirim
        self.filter = OneEuro()
        self.nilai = float(np.clip(pembaca(), 0, 100))
        self.terakhir_kirim = int(self.nilai)
        self.siap = False
        self.target = None
        self.terakhir_lihat = 0.0

    def sinkron(self):
        """Baca ulang nilai sistem lalu minta pengguna mencocokkan lagi."""
        self.nilai = float(np.clip(self.pembaca(), 0, 100))
        self.terakhir_kirim = int(self.nilai)
        self.siap = False
        self.filter.reset()

    def perbarui(self, target, now):
        self.target = target
        self.terakhir_lihat = now
        if not self.siap:
            if abs(target - self.nilai) <= TOLERANSI_PICKUP:
                self.siap = True
                self.filter.reset()
                self.filter(self.nilai, now)
            else:
                return
        halus = self.filter(target, now)
        if target >= 100:
            halus = 100.0
        elif target <= 0:
            halus = 0.0
        self.nilai = float(np.clip(halus, 0, 100))
        bulat = int(round(self.nilai))
        ujung = bulat in (0, 100) and bulat != self.terakhir_kirim
        if abs(bulat - self.terakhir_kirim) >= LANGKAH_MIN or ujung:
            self.kirim(bulat)
            self.terakhir_kirim = bulat

    def hilang(self, now):
        self.target = None
        if self.siap and now - self.terakhir_lihat > LEPAS_SETELAH:
            self.siap = False
            self.filter.reset()


# ----------------------------------------------------------------------
# PENAHAN GESTUR
# ----------------------------------------------------------------------
class TahanGestur:
    """True setelah gestur ditahan terus-menerus selama `durasi` detik."""

    def __init__(self, durasi):
        self.durasi = durasi
        self.mulai = None

    def reset(self):
        self.mulai = None

    def perbarui(self, aktif, now):
        if not aktif:
            self.mulai = None
            return False, 0.0
        if self.mulai is None:
            self.mulai = now
        progres = (now - self.mulai) / self.durasi
        if progres >= 1.0:
            self.mulai = None
            return True, 1.0
        return False, progres


# ----------------------------------------------------------------------
# MESIN KEADAAN (otak program, tidak bergantung pada kamera)
# ----------------------------------------------------------------------
class Mesin:
    def __init__(self, kecerahan, kal_data, mulai_aktif=False):
        self.kecerahan = kecerahan
        self.kal_data = kal_data
        self.keadaan = AKTIF if mulai_aktif else STANDBY
        self.sebelum_kal = self.keadaan
        self.kal = None
        self.t_bangun = TahanGestur(DURASI_BANGUN)
        self.t_kunci = TahanGestur(DURASI_KUNCI)
        self.progres = 0.0
        self.hilang_sejak = None
        self.pesan = ""
        self.pesan_hingga = 0.0
        self.rasio = None
        self.ada_telapak = False
        self.ada_kepalan = False

    # -- utilitas ------------------------------------------------------
    def _info(self, teks, now, detik=3.0):
        self.pesan = teks
        self.pesan_hingga = now + detik

    def _ke(self, keadaan, now, pesan, nada=None):
        self.keadaan = keadaan
        self.t_bangun.reset()
        self.t_kunci.reset()
        self.progres = 0.0
        self.hilang_sejak = None
        if keadaan == AKTIF:
            self.kecerahan.sinkron()
        self._info(pesan, now)
        if nada:
            bunyi(nada)

    def mulai_kalibrasi(self, now):
        if self.keadaan == KALIBRASI:
            return
        self.sebelum_kal = self.keadaan
        self.kal = Kalibrasi(now)
        self.keadaan = KALIBRASI

    # -- pembaruan per frame -------------------------------------------
    def perbarui(self, tangan, now):
        """tangan: list array (21,2) koordinat piksel, tiap tangan satu."""
        self.ada_telapak = any(telapak_terbuka(p) for p in tangan)
        self.ada_kepalan = bool(tangan) and all(kepalan(p) for p in tangan)
        # tangan pengontrol = yang paling besar di frame (paling dekat kamera)
        utama = max(tangan, key=ukuran_tangan) if tangan else None
        self.rasio = rasio_jari(utama) if utama is not None else None

        if self.keadaan == KALIBRASI:
            self.kal.perbarui(self.rasio, now)
            if self.kal.selesai:
                self._selesai_kalibrasi(now)
            return

        if self.keadaan in (STANDBY, TERKUNCI):
            bangun, self.progres = self.t_bangun.perbarui(
                self.ada_telapak, now
            )
            if bangun:
                if self.keadaan == STANDBY:
                    bangunkan_layar()
                    self._ke(AKTIF, now, "Layar menyala - mode AKTIF", 880)
                else:
                    self._ke(AKTIF, now, "Kunci dibuka - mode AKTIF", 880)
            return

        # ---- AKTIF ----
        if utama is not None and self.rasio is not None:
            self.kecerahan.perbarui(
                rasio_ke_persen(self.rasio, self.kal_data), now
            )
        else:
            self.kecerahan.hilang(now)

        if not tangan:
            if self.hilang_sejak is None:
                self.hilang_sejak = now
            elif now - self.hilang_sejak > WAKTU_HILANG:
                if MATIKAN_LAYAR_SAAT_STANDBY:
                    matikan_layar()
                self._ke(STANDBY, now, "Tidak ada tangan - STANDBY", 440)
                return
        else:
            self.hilang_sejak = None

        kunci, self.progres = self.t_kunci.perbarui(self.ada_kepalan, now)
        if kunci:
            self._ke(TERKUNCI, now, "Terkunci", 330)

    def _selesai_kalibrasi(self, now):
        lo, hi = self.kal.nilai
        if lo is not None and hi is not None and hi - lo >= 0.25:
            self.kal_data["rasio_min"] = lo
            self.kal_data["rasio_maks"] = hi
            simpan_kalibrasi(self.kal_data)
            pesan = f"Kalibrasi tersimpan ({lo:.2f} - {hi:.2f})"
        else:
            pesan = "Kalibrasi gagal, tekan C untuk ulang"
        self.kal = None
        self._ke(self.sebelum_kal, now, pesan)


# ----------------------------------------------------------------------
# TAMPILAN
# ----------------------------------------------------------------------
FONT = cv2.FONT_HERSHEY_SIMPLEX
WARNA_KEADAAN = {
    STANDBY: (160, 160, 160),
    AKTIF: (0, 220, 0),
    TERKUNCI: (0, 140, 255),
    KALIBRASI: (255, 200, 0),
}


def gambar_tangan(frame, pts):
    titik = [(int(x), int(y)) for x, y in pts]
    for a, b in KONEKSI:
        cv2.line(frame, titik[a], titik[b], (0, 255, 0), 2)
    for p in titik:
        cv2.circle(frame, p, 4, (255, 100, 0), -1)
    cv2.line(frame, titik[4], titik[8], (0, 0, 255), 3)
    cv2.circle(frame, titik[4], 7, (0, 255, 0), -1)
    cv2.circle(frame, titik[8], 7, (0, 255, 0), -1)


def gambar_bar(frame, x, y_atas, y_bawah, kendali, judul, warna):
    cv2.rectangle(frame, (x, y_atas), (x + 30, y_bawah), (255, 255, 255), 2)
    y_isi = int(np.interp(kendali.nilai, [0, 100], [y_bawah, y_atas]))
    cv2.rectangle(frame, (x + 2, y_isi), (x + 28, y_bawah - 2), warna, -1)
    if kendali.target is not None and not kendali.siap:
        y_t = int(np.interp(kendali.target, [0, 100], [y_bawah, y_atas]))
        cv2.line(frame, (x - 10, y_t), (x + 40, y_t), (0, 0, 255), 3)
    cv2.putText(frame, f"{judul} {int(kendali.nilai)}%",
                (x - 5, y_atas - 10), FONT, 0.55, (255, 255, 255), 2)


def gambar_hud(frame, mesin, tangan, fps, now):
    tinggi, lebar = frame.shape[:2]
    for pts in tangan:
        gambar_tangan(frame, pts)

    warna = WARNA_KEADAAN[mesin.keadaan]
    cv2.putText(frame, f"MODE: {mesin.keadaan}", (70, 35),
                FONT, 0.8, warna, 2)
    cv2.putText(frame, f"FPS: {fps:.0f}", (lebar - 110, 30),
                FONT, 0.55, (200, 200, 200), 1)

    petunjuk = {
        STANDBY: "Tahan telapak terbuka 1 detik untuk menyalakan",
        TERKUNCI: "Tahan telapak terbuka 1 detik untuk membuka kunci",
        AKTIF: "Cubit/renggangkan jari = kecerahan | Kepalan 1,5 dtk: kunci",
    }
    if mesin.keadaan in petunjuk:
        cv2.putText(frame, petunjuk[mesin.keadaan], (70, 62),
                    FONT, 0.5, (255, 255, 255), 1)

    if mesin.keadaan == KALIBRASI and mesin.kal is not None:
        cv2.putText(frame, mesin.kal.teks(now), (30, tinggi // 2),
                    FONT, 0.7, (0, 255, 255), 2)
    else:
        # bilah progres menahan gestur
        if mesin.progres > 0:
            cv2.rectangle(frame, (70, 75), (270, 90), (255, 255, 255), 1)
            cv2.rectangle(frame, (70, 75),
                          (70 + int(200 * mesin.progres), 90), warna, -1)
        # status gestur (membantu penyetelan ambang)
        status = []
        if mesin.ada_telapak:
            status.append("telapak")
        if mesin.ada_kepalan:
            status.append("kepalan")
        if status:
            cv2.putText(frame, "Gestur: " + ", ".join(status), (70, 108),
                        FONT, 0.5, (0, 255, 255), 1)

    if mesin.keadaan == AKTIF:
        y_atas, y_bawah = 150, tinggi - 40
        gambar_bar(frame, 30, y_atas, y_bawah, mesin.kecerahan,
                   "Cerah", (0, 200, 255))
        k = mesin.kecerahan
        if k.target is not None and not k.siap:
            cv2.putText(frame, "Cocokkan jari dengan bar (garis merah)",
                        (70, tinggi - 15), FONT, 0.55, (0, 0, 255), 2)

    if now < mesin.pesan_hingga:
        cv2.putText(frame, mesin.pesan, (70, tinggi - 45 if
                    mesin.keadaan != AKTIF else tinggi - 40),
                    FONT, 0.65, (0, 255, 255), 2)


# ----------------------------------------------------------------------
# PROGRAM UTAMA
# ----------------------------------------------------------------------
def ambil_tangan(hasil, lebar, tinggi):
    daftar = []
    for lm in hasil.hand_landmarks or []:
        daftar.append(np.array(
            [(p.x * lebar, p.y * tinggi) for p in lm], dtype=float
        ))
    return daftar


def baca_argumen():
    p = argparse.ArgumentParser(
        description="Kontrol kecerahan layar dengan gestur tangan"
    )
    p.add_argument("--indeks-kamera", type=int, default=INDEKS_KAMERA)
    p.add_argument("--tanpa-jendela", action="store_true",
                   help="jalan di background tanpa menampilkan kamera")
    p.add_argument("--mulai-aktif", action="store_true",
                   help="langsung mode AKTIF (default: STANDBY)")
    p.add_argument("--kalibrasi", action="store_true",
                   help="mulai dengan kalibrasi")
    return p.parse_args()


def main():
    args = baca_argumen()

    if not os.path.isfile(MODEL):
        raise SystemExit(
            "File hand_landmarker.task tidak ditemukan!\n"
            "Letakkan file model di folder yang sama dengan program."
        )
    if sbc is None:
        raise SystemExit(
            "Modul screen_brightness_control belum terpasang.\n"
            "Jalankan: pip install -r requirements.txt"
        )

    if ADA_WINDOWS:
        kamera = cv2.VideoCapture(args.indeks_kamera, cv2.CAP_DSHOW)
    else:
        kamera = cv2.VideoCapture(args.indeks_kamera)
    if not kamera.isOpened():
        kamera.release()
        raise SystemExit("Kamera tidak dapat dibuka.")

    kecerahan = Kendali("kecerahan", baca_kecerahan,
                        PengirimAsinkron(atur_kecerahan).kirim)
    mesin = Mesin(kecerahan, muat_kalibrasi(),
                  mulai_aktif=args.mulai_aktif)
    if args.kalibrasi:
        mesin.mulai_kalibrasi(time.monotonic())

    Vision = mp.tasks.vision
    opsi = Vision.HandLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=MODEL),
        running_mode=Vision.RunningMode.VIDEO,
        num_hands=2,
        min_hand_detection_confidence=0.7,
        min_hand_presence_confidence=0.6,
        min_tracking_confidence=0.6,
    )

    cegah_sleep(True)
    mulai = time.monotonic()
    waktu_terakhir = -1
    fps = 0.0
    t_prev = time.monotonic()
    judul = "Kontrol Tangan (C: kalibrasi, Q: keluar)"

    try:
        with Vision.HandLandmarker.create_from_options(opsi) as detektor:
            while True:
                awal = time.monotonic()
                ok, frame = kamera.read()
                if not ok:
                    print("Gagal membaca kamera.")
                    break

                frame = cv2.flip(frame, 1)
                tinggi, lebar = frame.shape[:2]
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                gambar = mp.Image(image_format=mp.ImageFormat.SRGB,
                                  data=rgb)

                waktu_ms = int((time.monotonic() - mulai) * 1000)
                waktu_ms = max(waktu_ms, waktu_terakhir + 1)
                waktu_terakhir = waktu_ms
                hasil = detektor.detect_for_video(gambar, waktu_ms)

                now = time.monotonic()
                tangan = ambil_tangan(hasil, lebar, tinggi)
                mesin.perbarui(tangan, now)

                dt = now - t_prev
                t_prev = now
                if dt > 0:
                    fps = 0.9 * fps + 0.1 * (1.0 / dt)

                if not args.tanpa_jendela:
                    gambar_hud(frame, mesin, tangan, fps, now)
                    cv2.imshow(judul, frame)
                    tombol = cv2.waitKey(1) & 0xFF
                    if tombol in (ord("q"), 27):
                        break
                    if tombol == ord("c"):
                        mesin.mulai_kalibrasi(time.monotonic())

                # batasi FPS agar hemat daya saat tidak dipakai
                batas = {STANDBY: FPS_STANDBY, TERKUNCI: FPS_TERKUNCI,
                         AKTIF: FPS_AKTIF, KALIBRASI: FPS_AKTIF}[mesin.keadaan]
                if batas > 0:
                    sisa = 1.0 / batas - (time.monotonic() - awal)
                    if sisa > 0:
                        time.sleep(sisa)
    except KeyboardInterrupt:
        pass
    finally:
        cegah_sleep(False)
        kamera.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
