<div align="center">

# M4DI~UciH4 GOLD TERMINAL PRO

**Institutional Gold Market Intelligence & Analytical Decision-Support Terminal**

[![Version](https://img.shields.io/badge/version-1.0.0-E5A83B?style=for-the-badge)](https://github.com/RizkyEvory/M4DI-GOLD-TERMINAL-PRO)
[![Python](https://img.shields.io/badge/Python-3.11%2B%20%7C%20FastAPI-16B981?style=for-the-badge&logo=python&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React%2018-TypeScript%20%7C%20Vite-38BDF8?style=for-the-badge&logo=react&logoColor=white)](https://react.dev/)
[![Database](https://img.shields.io/badge/SQLite-16%20Tables%20WAL-91A0B5?style=for-the-badge&logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![Platform](https://img.shields.io/badge/Windows%2011-Localhost%20Single--Origin-0A192F?style=for-the-badge&logo=windows&logoColor=white)](#instalasi--menjalankan-di-windows-11)

**Author / Brand:** `M4DI~UciH4` ([github.com/RizkyEvory](https://github.com/RizkyEvory))  
**Primary Instrument:** `XAUUSD` (Gold Spot) &nbsp;|&nbsp; **Secondary Instrument:** `GC` (COMEX Gold Futures)

</div>

---

> **Analytical Decision-Support Only**  
> Terminal ini adalah sistem **riset dan pendukung keputusan analisis pasar emas**, bukan robot trading otonom. Sistem ini **tidak pernah** mengeksekusi order nyata ke broker, **tidak memalsukan harga/berita/forecast**, dan otomatis memblokir sinyal apabila kualitas data berstatus `STALE`, `OFFLINE`, `UNVERIFIED`, atau tidak lengkap.

---

## Daftar Isi

1. [Fitur Utama & 12 Modul Terminal](#-fitur-utama--12-modul-terminal)
2. [Arsitektur & Teknologi](#-arsitektur--teknologi)
3. [Instalasi & Menjalankan di Windows 11](#-instalasi--menjalankan-di-windows-11)
4. [Cara Pakai Setiap Modul](#-cara-pakai-setiap-modul)
5. [Cara Mendapatkan & Memasang API Key](#-cara-mendapatkan--memasang-api-key)
6. [Cara Menghubungkan ke MetaTrader 5 (MT5)](#-cara-menghubungkan-ke-metatrader-5-mt5)
7. [Engine Kualitas Data & Jaminan Transparansi](#-engine-kualitas-data--jaminan-transparansi)
8. [Menjalankan Automated Test](#-menjalankan-automated-test)
9. [Keamanan & Dokumentasi Tambahan](#-keamanan--dokumentasi-tambahan)

---

## Fitur Utama & 12 Modul Terminal

| No | Modul | Fungsi Utama |
| :-: | :--- | :--- |
| **01** | **COMMAND CENTER** | Dashboard terpadu: harga `XAUUSD` Spot, `GC` Gold Futures, `DXY`, `US10Y` Nominal vs `DFII10` Real Yield, sesi aktif (Asia/London/New York), status provider, berita penting, kalender ekonomi, serta bias gabungan Fundamental / Technical / Quantitative. |
| **02** | **MARKET** | Chart candlestick interaktif TradingView Lightweight Charts (`M1` hingga `W1` sesuai kemampuan sumber data), overlay EMA, Support/Resistance, import CSV OHLCV manual, dan integrasi **MT5 Read-Only Bridge**. Tidak pernah memalsukan candle intraday dari data harian. |
| **03** | **MACRO** | Memantau **10 seri FRED** (`CPIAUCSL`, `CPILFESL`, `PCEPI`, `PCEPILFE`, `FEDFUNDS`, `DGS10`, `DFII10`, `UNRATE`, `PAYEMS`, `T10YIE`) lengkap dengan *Observation Date* vs *Release Date* serta analisis korelasi terhadap emas. |
| **04** | **CALENDAR** | Jadwal rilis ekonomi (default zona waktu **`Asia/Jakarta`**, dapat diubah), filter Impact & mata uang, countdown rilis, import CSV, input event manual, dan jadwal resmi FOMC. |
| **05** | **NEWS** | Agregator RSS resmi/publik (Federal Reserve, MarketWatch, Yahoo Finance) dengan deduplikasi SHA-256 dan pemisahan konten berita eksternal sebagai data tidak terpercaya. |
| **06** | **TECHNICAL** | Perhitungan matematis closed-bar: EMA `20/50/100/200`, ATR `14`, Rolling Volatility, Swing High/Low terkonfirmasi, **BOS / CHoCH**, Support & Resistance, serta pemisahan tegas antara candle provisional intrabar dan sinyal confirmed. |
| **07** | **QUANT** | Pearson, Spearman, dan Rolling Correlation pada timestamp tersinkronisasi, Volatility Percentile, Z-Score Anomaly Detection, distribusi return, Maximum Drawdown, dan Reaction Study. |
| **08** | **REGIME** | Detektor deterministik 7 kondisi pasar (*Trending Bullish*, *Trending Bearish*, *Sideways*, *High Volatility*, *Low Volatility*, *Breakout*, *Potential Transition*) lengkap dengan bukti, threshold, confidence, dan syarat invalidasi. |
| **09** | **AI ANALYST** | Asisten riset opsional multi-provider (**OpenRouter `openrouter/free`**, **DeepSeek**, **OpenAI**, **Anthropic Claude**) dengan prompt terstruktur dari telemetri backend dan guardrail anti-halusinasi harga. Tanpa API key pun 100% modul analitik tetap berjalan. |
| **10** | **SIGNALS** | Scoring bobot riset awal (`40% Fundamental / 35% Technical / 25% Quantitative`), pemisahan **Directional Bias** vs **Technical Setup** vs **Entry Confirmation**, skenario SL/TP/R:R, dan blokir otomatis jika data `STALE`/`OFFLINE`/`UNVERIFIED`. |
| **11** | **BACKTEST** | Simulasi historis bebas look-ahead bias (sinyal candle close dieksekusi pada open bar berikutnya), pemodelan spread, slippage, dan komisi, serta pembagian **Train / Out-of-Sample Test / Walk-Forward** berlabel `is_hypothetical: true`. |
| **12** | **SETTINGS** | System Control Center: konfigurasi API key (tersimpan backend-only & tampil masked), ping kesehatan provider, kontrol cache, backup database SQLite, dan audit log. |

---

## Arsitektur & Teknologi

```text
+-------------------------------------------------------------------+
|                   REACT + TYPESCRIPT FRONTEND                     |
|  Vite · Tailwind · Lightweight Charts · Plotly · Zustand · Query  |
+---------------------------------+---------------------------------+
                                  | HTTP / REST (localhost:8000)
                                  v
+-------------------------------------------------------------------+
|                  FASTAPI MODULAR MONOLITH BACKEND                 |
|  Market · Macro · Calendar · News · Technical · Quant · Regime    |
|  Signal & Risk · Backtesting · AI Analyst · Data Quality Engine   |
+----------------+---------------------------------+----------------+
                 |                                 |
                 v                                 v
+---------------------------------+ +-------------------------------+
|        LOCAL SQLITE (WAL)       | |   EXTERNAL & LOCAL ADAPTERS   |
| 16 Normalized Tables + Backups  | | MT5 · Metals.Dev · AlphaVant. |
| Alembic Migrations + Seed Data  | | FRED · Yahoo · RSS · OpenRout.|
+---------------------------------+ +-------------------------------+
```

- **Backend:** Python 3.11+ (tested on Python 3.14), FastAPI, Uvicorn, Pydantic v2, SQLAlchemy 2.0, Alembic, Pandas, NumPy, SciPy, HTTPX, Pytest.
- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, Lightweight Charts, Plotly.js, TanStack Query, Zustand, Lucide Icons.
- **Database:** SQLite (`data/database/m4di_gold_terminal.db`) dengan 16 tabel ternormalisasi.

---

## Instalasi & Menjalankan di Windows 11

### Prasyarat
- **Windows 11** (64-bit)
- **Python 3.11+** (tersedia di PATH)
- **Node.js 18+** & `npm`
- *(Opsional)* **MetaTrader 5** terminal jika ingin feed harga broker langsung & timeframe intraday `M1`–`W1`

### 1. Clone Repository
```powershell
git clone https://github.com/RizkyEvory/M4DI-GOLD-TERMINAL-PRO.git
cd M4DI-GOLD-TERMINAL-PRO
```

### 2. Instalasi Otomatis (Direkomendasikan)
Jalankan script installer dari root folder project:
```bat
install.bat
```
Script [`install.bat`](install.bat) otomatis akan:
1. Menyalin [`.env.example`](.env.example) menjadi `.env` lokal jika belum ada.
2. Membuat virtual environment Python di `.venv`.
3. Menginstall dependensi backend (`requirements.txt`).
4. Menjalankan migrasi Alembic (`b5c9b00c6484_initial_16_tables`) & mengisi referensi awal SQLite.
5. Menginstall dependensi frontend dan mem-build bundle produksi ke `frontend/dist/`.

### 3. Menjalankan Terminal
```bat
start.bat
```
Atau jalankan manual melalui PowerShell:
```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```
Setelah berjalan, buka browser di **`http://127.0.0.1:8000`**.

---

## Cara Pakai Setiap Modul

1. **Cek Kualitas Data di Header & `SETTINGS`**  
   Perhatikan badge kualitas pada setiap panel (`LIVE`, `DELAYED`, `STALE`, `OFFLINE`, `UNVERIFIED`). Untuk memantau koneksi semua sumber data, buka tab **`SETTINGS`** dan klik **`Ping`** pada provider yang diinginkan.
2. **Pantau Ringkasan di `COMMAND CENTER`**  
   Lihat harga terbaru `XAUUSD` Spot, `GC` Futures, indeks dolar `DXY`, yield nominal vs real yield AS, sesi trading aktif, serta ringkasan bias.
3. **Analisis Chart & Struktur di `MARKET` dan `TECHNICAL`**  
   - Pilih simbol **`XAUUSD`** (Spot) atau **`GC`** (Futures) dan timeframe.
   - Jika belum menyambungkan MT5, timeframe `D1` tersedia untuk `XAUUSD` melalui Alpha Vantage, sedangkan intraday futures tersedia melalui `GC` (Yahoo Finance).
   - Anda juga dapat mengunggah data historis OHLCV sendiri lewat fitur **Import CSV**.
4. **Riset Fundamental & Quant di `MACRO`, `CALENDAR`, `NEWS`, `QUANT`, dan `REGIME`**  
   - Gunakan tab **`MACRO`** untuk membandingkan tren suku bunga riil (`DFII10`) vs harga emas.
   - Gunakan **`CALENDAR`** (otomatis `Asia/Jakarta`) untuk memfilter rilis `HIGH` impact USD.
   - Gunakan **`QUANT`** & **`REGIME`** untuk membaca korelasi sinkron, persentil volatilitas, serta rezim pasar saat ini.
5. **Evaluasi Skenario & Uji Strategi di `SIGNALS` dan `BACKTEST`**  
   - **`SIGNALS`** memisahkan arah bias vs konfirmasi entry dan menampilkan alasan pendukung/kontradiktif.
   - **`BACKTEST`** menjalankan simulasi dengan spread, slippage, dan split Out-of-Sample tanpa bocoran data masa depan.
6. **Konsultasi Data Terstruktur di `AI ANALYST`** *(Opsional)*  
   Pilih provider AI yang key-nya sudah diisi (misalnya **`OpenRouter (openrouter/free)`**), pilih template (*Bull vs Bear*, *Macro Summary*, *Scenario Analysis*, dll.), lalu klik **`RUN AI ANALYSIS`**.

---

## Cara Mendapatkan & Memasang API Key

> **Catatan:** Seluruh API key disimpan secara lokal di file `.env` pada komputer Anda (**tidak pernah dikirim ke repository GitHub atau diekspos mentah ke browser**).

### Ringkasan Provider Data & AI

| Provider | Variabel `.env` | Fungsi di Terminal | Tier Gratis | Link Daftar |
| :--- | :--- | :--- | :--- | :--- |
| **Alpha Vantage** | `ALPHA_VANTAGE_API_KEY` | Spot Gold (`GOLD_SILVER_SPOT`) & Daily OHLC (`FX_DAILY`) | Gratis (25 req/hari / 5 req/menit) | [alphavantage.co/support/#api-key](https://www.alphavantage.co/support/#api-key) |
| **Metals.Dev** | `METALS_DEV_API_KEY` | Live Spot Gold Snapshot (`XAUUSD`) | Gratis (100 req/bulan — dilindungi rate limit 2 req/mnt + cache `>= 120s`) | [metals.dev](https://metals.dev/) |
| **FRED** | `FRED_API_KEY` | 10 Data Makro AS (CPI, Core PCE, FedFunds, Real Yield, NFP) | Gratis (endpoint CSV publik tetap jalan walau key kosong) | [fred.stlouisfed.org/docs/api/api_key.html](https://fred.stlouisfed.org/docs/api/api_key.html) |
| **OpenRouter** | `OPENROUTER_API_KEY` | AI Analyst (`OPENROUTER_MODEL="openrouter/free"`) | Gratis untuk router model `openrouter/free` | [openrouter.ai/keys](https://openrouter.ai/keys) |
| **DeepSeek** | `DEEPSEEK_API_KEY` | AI Analyst (`deepseek-chat`) | Sesuai kuota akun | [platform.deepseek.com](https://platform.deepseek.com/) |
| **OpenAI** | `OPENAI_API_KEY` | AI Analyst (`gpt-4o-mini`) | Sesuai kuota akun | [platform.openai.com/api-keys](https://platform.openai.com/api-keys) |
| **Anthropic** | `ANTHROPIC_API_KEY` | AI Analyst (`claude-3-5-sonnet-20241022`) | Sesuai kuota akun | [console.anthropic.com](https://console.anthropic.com/) |

### Langkah Mendapatkan Key Utama Gratis

#### 1. Alpha Vantage (`ALPHA_VANTAGE_API_KEY`)
1. Buka [https://www.alphavantage.co/support/#api-key](https://www.alphavantage.co/support/#api-key).
2. Isi kategori penggunaan, organisasi, dan email Anda, lalu klik **GET FREE API KEY**.
3. Key akan langsung tampil di layar — salin key tersebut.
4. Di terminal ini, adapter Alpha Vantage memakai endpoint live **`GOLD_SILVER_SPOT`** (`symbol=GOLD`) untuk harga spot `XAUUSD` dan **`FX_DAILY`** untuk candle harian.

#### 2. Metals.Dev (`METALS_DEV_API_KEY`)
1. Daftar dan login di [https://metals.dev](https://metals.dev).
2. Masuk ke **Dashboard / API Keys** lalu salin API Key Anda.
3. Prioritas quote `XAUUSD` Spot di terminal ini adalah: **MT5 Bridge → Metals.Dev → Alpha Vantage**.

#### 3. OpenRouter dengan Model Gratis `openrouter/free` (`OPENROUTER_API_KEY`)
1. Login ke [https://openrouter.ai](https://openrouter.ai), lalu buka menu **Keys** ([https://openrouter.ai/keys](https://openrouter.ai/keys)).
2. Klik **Create Key**, beri nama (misal `M4DI-GOLD-TERMINAL`), lalu salin key (`sk-or-v1-...`).
3. Secara default terminal ini memakai model **`openrouter/free`** agar bisa menggunakan modul **`AI ANALYST`** secara gratis.

#### 4. FRED (`FRED_API_KEY`) — Opsional
- Tanpa key pun data makro FRED sudah otomatis ditarik lewat feed CSV publik resmi FRED.
- Jika ingin menggunakan API key resmi FRED, daftar akun di [https://fredaccount.stlouisfed.org](https://fredaccount.stlouisfed.org) dan buat key di halaman API Keys.

### Cara Memasukkan API Key ke Aplikasi
Anda dapat memilih salah satu dari dua cara berikut:
- **Cara 1 — Lewat UI (`SETTINGS`):**
  1. Buka tab **`SETTINGS`** di `http://127.0.0.1:8000`.
  2. Isi kolom **`ALPHA VANTAGE KEY`**, **`METALS.DEV KEY`**, **`OPENROUTER KEY`**, dll.
  3. Klik **`Save Backend Config`**. Key otomatis tersimpan aman di `.env` lokal dan di-reload.
  4. Klik **`Ping`** di tabel **Provider Health** untuk memastikan statusnya **`LIVE`**.
- **Cara 2 — Edit `.env` langsung:**
  Isi variabel di file `.env` (jangan pernah edit `.env.example` dengan key asli jika akan di-commit), lalu simpan dan restart backend jika perlu.

---

## Cara Menghubungkan ke MetaTrader 5 (MT5)

Integrasi MT5 di terminal ini bersifat **100% Read-Only** ([`mt5_bridge.py`](backend/app/providers/mt5_bridge.py)): hanya membaca harga tick dan history candle (`M1`, `M5`, `M15`, `M30`, `H1`, `H4`, `D1`, `W1`) dari aplikasi MetaTrader 5 lokal Anda.

### Langkah-Langkah Koneksi MT5

1. **Install Paket Python `MetaTrader5` ke `.venv`**  
   Buka PowerShell di folder project dan jalankan:
   ```powershell
   .\.venv\Scripts\python.exe -m pip install MetaTrader5
   ```
   > Gunakan `.\.venv\Scripts\python.exe -m pip ...` (bukan `pip.exe` langsung) untuk menghindari blokir Windows Application Control pada shim `.exe`.

2. **Buka & Login Aplikasi MetaTrader 5**
   - Jalankan terminal MetaTrader 5 Anda (misalnya `C:\Program Files\MetaTrader 5\terminal64.exe`) dan login ke akun demo/live broker Anda.
   - Biarkan jendela MT5 tetap terbuka selama terminal analitik berjalan.
   - Buka panel **Market Watch** (`Ctrl+M` / `Ctrl+U`) dan pastikan simbol Gold broker Anda aktif/terlihat.

3. **Sesuaikan Nama Simbol Broker di `.env`**  
   Setiap broker memakai nama simbol yang bisa berbeda (misalnya `XAUUSD`, `XAUUSDm`, `XAUUSD.vxc`, `XAUUSD.r`, atau `GOLD`). Buka file `.env` dan samakan persis dengan nama di **Market Watch** MT5 Anda:
   ```env
   MT5_ENABLED="true"
   MT5_XAUUSD_SYMBOL="XAUUSD.vxc"
   MT5_DXY_SYMBOL="DXY"
   MT5_GC_SYMBOL="GOLD"
   ```
   *(Opsional)* Broker Forex/CFD biasanya memakai waktu server **UTC+2 / UTC+3**. Terminal sudah mendeteksi selisih waktu server broker ke UTC secara otomatis; jika perlu override manual, tambahkan:
   ```env
   MT5_SERVER_UTC_OFFSET_HOURS="2"
   ```

4. **Aktifkan & Restart Backend**
   - Centang **`Enable Read-Only Local MetaTrader 5 Bridge (Optional)`** di tab **`SETTINGS`** → klik **`Save Backend Config`** (atau pastikan `MT5_ENABLED="true"` di `.env`).
   - Restart server backend agar paket `MetaTrader5` dan konfigurasi baru termuat:
     ```bat
     start.bat
     ```

5. **Verifikasi Status `LIVE`**
   - Buka tab **`SETTINGS`** → pada baris **`mt5_bridge`** klik **`Ping`**.
   - Jika terhubung, status berubah menjadi **`LIVE`** dengan keterangan nama terminal dan build MT5.
   - Setelah aktif, **`XAUUSD` Spot** serta seluruh timeframe intraday **`M1`–`W1`** di tab **`MARKET`** otomatis mengambil feed langsung dari MT5 Anda.

---

## Engine Kualitas Data & Jaminan Transparansi

Setiap harga dan candle selalu menyertakan status kualitas eksplisit:

| Status | Arti | Perilaku Terminal |
| :--- | :--- | :--- |
| **`LIVE`** | Data valid dalam batas kesegaran (`<= 120` detik untuk quote) | Dapat dipakai penuh oleh Signal & Analytics Engine |
| **`DELAYED`** | Data valid namun memang tertunda (mis. rilis harian / Yahoo Finance) | Ditampilkan dengan badge kuning + informasi keterlambatan |
| **`STALE`** | Data melewati ambang batas kesegaran | Tidak pernah dilabeli `LIVE`; memblokir sinyal trading aktif |
| **`OFFLINE`** | Provider belum dikonfigurasi, timeout, atau kuota habis | Fallback jujur ke cache SQLite jika ada & catat error |
| **`UNVERIFIED`** | Timestamp tidak valid / future-skew / harga `<= 0` | Ditolak dari perhitungan sinyal & dicatat di audit log |

---

## Menjalankan Automated Test

### Backend Tests (Pytest — 21 Unit & Integration Tests)
```powershell
.\.venv\Scripts\python.exe -m pytest backend/app/tests -v
```

### Frontend Unit Tests & Production Build
```powershell
cd frontend
npm test
npm run build
```

---

## Keamanan & Dokumentasi Tambahan

### Checklist Keamanan
- **Jangan pernah** meng-commit atau mengunggah file `.env` Anda ke GitHub. Repository ini sudah mengamankan `.env`, `data/database/*.db`, `data/backups/*`, `logs/*.log`, `.venv/`, dan `frontend/node_modules/` di dalam [`.gitignore`](.gitignore).
- Seluruh API key hanya dibaca oleh backend FastAPI; endpoint `/api/system/settings` hanya mengirim nilai *masked* (contoh: `sk-or...1234`) ke browser.
- Server secara default hanya melakukan binding ke **`127.0.0.1`** (localhost).

### Dokumentasi Teknis Lengkap
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — Arsitektur modular monolith & alur data
- [docs/DATA_DICTIONARY.md](docs/DATA_DICTIONARY.md) — Skema 16 tabel SQLite & definisi kolom
- [docs/API_REFERENCE.md](docs/API_REFERENCE.md) — Daftar endpoint REST API & kontrak JSON
- [docs/TEST_REPORT.md](docs/TEST_REPORT.md) — Laporan cakupan pengujian sistem
- [docs/PROJECT_STATUS.md](docs/PROJECT_STATUS.md) — Status modul & verifikasi implementasi

---

<div align="center">

**M4DI~UciH4 GOLD TERMINAL PRO** · Built for Institutional-Grade Gold Market Research

</div>
