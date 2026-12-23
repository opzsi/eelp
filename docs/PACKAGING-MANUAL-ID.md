# Panduan Paket Implementasi EELP

Rilis 1.3.0.0. Panduan ini untuk tim implementasi yang memasang EELP di tenant Microsoft 365 milik klien sebagai pilot implementasi dengan harga tetap. Isinya: apa saja yang ada di paket, apa yang harus disiapkan klien, cara mengisi dan memeriksa file konfigurasi, cara memasang, meng-upgrade, dan rollback, lalu uji penerimaan, serah terima, lingkungan demo, dan langkah yang hanya bisa dikerjakan pemilik.

Status dokumen: semua bagian sudah ditulis. Langkah di bagian 5 sampai 16 belum pernah dijalankan di tenant mana pun; alat-alatnya baru diuji secara offline (lihat bagian 5.1 dan `docs/packaging-qa-report.md`). Uji penerimaan (bagian 12) dan pertanyaan klien yang sebenarnya (bagian 14) baru bisa diisi hasilnya setelah pilot berjalan. Daftar komponen yang lengkap ada di `docs/packaging-inventory.md` (bahasa Inggris); panduan ini merangkumnya dan tidak menggantikannya.

Aturan bahasa sama dengan `MANUAL.md`: label antarmuka, nilai status, nama file, dan nama objek platform (flow, list, library, environment, environment variable, connection reference, solution) ditulis apa adanya dalam bahasa Inggris.

## Daftar isi

- [1. Apa itu paket implementasi EELP](#1-apa-itu-paket-implementasi-eelp)
   - [1.1 Kondisi paket saat ini, apa adanya](#11-kondisi-paket-saat-ini-apa-adanya)
   - [1.2 Arti status di inventaris](#12-arti-status-di-inventaris)
- [2. Pilihan sumber data](#2-pilihan-sumber-data)
- [3. Prasyarat](#3-prasyarat)
   - [3.1 Yang disiapkan klien](#31-yang-disiapkan-klien)
   - [3.2 Yang disiapkan tim implementasi](#32-yang-disiapkan-tim-implementasi)
   - [3.3 Catatan lisensi](#33-catatan-lisensi)
- [4. Kontrak konfigurasi penerapan](#4-kontrak-konfigurasi-penerapan)
   - [4.1 Memulai file klien](#41-memulai-file-klien)
   - [4.2 Isi file](#42-isi-file)
   - [4.3 Environment variable yang wajib diisi](#43-environment-variable-yang-wajib-diisi)
   - [4.4 Connection reference](#44-connection-reference)
   - [4.5 Arti error dan peringatan](#45-arti-error-dan-peringatan)
   - [4.6 Menjalankan pengujian pemeriksa](#46-menjalankan-pengujian-pemeriksa)
- [5. Penerapan baru (install)](#5-penerapan-baru-install)
   - [5.1 Dulu uji coba, baru sungguhan](#51-dulu-uji-coba-baru-sungguhan)
   - [5.2 Pemeriksaan sebelum mulai](#52-pemeriksaan-sebelum-mulai)
   - [5.3 Menjalankan penerapan](#53-menjalankan-penerapan)
   - [5.4 Soal tautan aplikasi di penerapan pertama](#54-soal-tautan-aplikasi-di-penerapan-pertama)
   - [5.5 Uji smoke setelah penerapan](#55-uji-smoke-setelah-penerapan)
- [6. Upgrade](#6-upgrade)
- [7. Rollback](#7-rollback)
- [8. Managed, unmanaged, dan nomor versi](#8-managed-unmanaged-dan-nomor-versi)
- [9. Solution checker](#9-solution-checker)
- [10. Peran dan hak akses](#10-peran-dan-hak-akses)
- [11. Penanganan masalah penerapan](#11-penanganan-masalah-penerapan)
- [12. Uji penerimaan pilot](#12-uji-penerimaan-pilot)
   - [12.1 Persiapan](#121-persiapan)
   - [12.2 Paket uji](#122-paket-uji)
   - [12.3 Kriteria lolos](#123-kriteria-lolos)
   - [12.4 Bukti yang diserahkan](#124-bukti-yang-diserahkan)
   - [12.5 Daftar periksa penerimaan dan pemeriksanya](#125-daftar-periksa-penerimaan-dan-pemeriksanya)
- [13. Serah terima dan dukungan](#13-serah-terima-dan-dukungan)
   - [13.1 Yang diserahkan](#131-yang-diserahkan)
   - [13.2 Kepemilikan akun dan komponen](#132-kepemilikan-akun-dan-komponen)
   - [13.3 Dukungan selama dan setelah pilot](#133-dukungan-selama-dan-setelah-pilot)
   - [13.4 Daftar periksa serah terima](#134-daftar-periksa-serah-terima)
   - [13.5 Templat lingkup pilot dan catatan serah terima](#135-templat-lingkup-pilot-dan-catatan-serah-terima)
- [14. Pertanyaan yang sering muncul](#14-pertanyaan-yang-sering-muncul)
- [15. Lingkungan demo dan reset data demo](#15-lingkungan-demo-dan-reset-data-demo)
   - [15.1 Menyiapkan lingkungan demo](#151-menyiapkan-lingkungan-demo)
   - [15.2 Data contoh](#152-data-contoh)
   - [15.3 Reset sebelum demo berikutnya](#153-reset-sebelum-demo-berikutnya)
   - [15.4 Pengaman supaya reset tidak pernah menyentuh produksi](#154-pengaman-supaya-reset-tidak-pernah-menyentuh-produksi)
- [16. Langkah yang hanya bisa dikerjakan pemilik](#16-langkah-yang-hanya-bisa-dikerjakan-pemilik)
- [17. Glosarium](#17-glosarium)

## 1. Apa itu paket implementasi EELP

EELP adalah solusi siklus hidup karyawan di atas Power Apps, Power Automate, SharePoint Online, dan (sebagai opsi eksperimental) Dataverse. Modulnya: onboarding, cuti, klaim biaya, aset, tamu, persetujuan dokumen, kotak masuk persetujuan, dan ringkasan operasional.

Paket implementasi adalah kumpulan file di repositori ini yang dibawa tim implementasi ke tenant klien. Perlu dipahami sejak awal: EELP **bukan layanan SaaS**. Tidak ada server milik kami yang menyimpan data klien. Semua komponen dipasang di tenant dan environment milik klien sendiri, dan datanya tetap di sana.

Isi paket secara garis besar:

| Bagian | Isi | Status |
|---|---|---|
| Aplikasi EELP | Spesifikasi 19 layar dan kode sumber YAML untuk ditempel di Power Apps Studio | Dibangun manual di Studio; belum ada file `.msapp` |
| 13 flow | Definisi flow versi SharePoint di `flow/`, versi Dataverse di `flow/dataverse/` | Definisi siap impor; versi Dataverse masih eksperimental |
| Struktur SharePoint | Template PnP berisi 14 list, 1 library, dan pengaturan keamanannya | Siap dipakai lewat skrip |
| Grup dan hak akses | 5 grup SharePoint dan 2 permission level | Siap dipakai lewat skrip |
| Model Dataverse | 15 tabel, 5 security role, sumber solution `EELPCore` | Eksperimental, belum pernah di-pack atau diimpor |
| Skrip PowerShell | Penerapan template, keamanan, migrasi rilis lama, data contoh, reset data demo | Siap dipakai; skrip reset demo (bagian 15) belum pernah dijalankan |
| Konfigurasi penerapan | Template file pengaturan dan alat pemeriksanya | Siap dipakai (bagian 4) |
| Dokumentasi dan pengujian | Panduan, validator, simulator flow dan persona | Siap dipakai |

### 1.1 Kondisi paket saat ini, apa adanya

Sampaikan poin berikut kepada klien sebelum kontrak ditandatangani:

- **Belum ada managed solution yang diekspor dari tenant live.** Paket ini berisi file sumber. Managed solution yang memuat aplikasi, flow versi SharePoint, environment variable, dan connection reference baru bisa dibuat setelah pemilik repositori membangun EELP di environment pengembangan lalu mengekspornya.
- **Belum ada yang dipasang di tenant mana pun dalam pekerjaan pengemasan ini.** Tidak ada tenant yang diakses, tidak ada yang dipublikasikan, dan tidak ada pembelian.
- **Dataverse variant: experimental, excluded from release claims until a runtime smoke test passes.** Artinya, versi Dataverse belum boleh dijual sebagai kemampuan yang sudah teruji. Pilot standar memakai SharePoint.
- **Aplikasi belum berbentuk paket siap impor.** Tim membangunnya di Power Apps Studio mengikuti `docs/studio-build-checklist.md` dan `app/src/README.md`.

### 1.2 Arti status di inventaris

| Status | Artinya |
|---|---|
| ships | File di repositori sudah menjadi hasil kerja yang bisa langsung dipakai |
| spec-only | Baru berupa spesifikasi atau kode sumber; harus dibangun manual di tenant |
| owner-export-needed | Baru jadi paket portabel setelah pemilik membangunnya di tenant lalu mengekspor managed solution |

## 2. Pilihan sumber data

Pilot standar memakai **SharePoint**. Pilihan ini yang tercakup klaim rilis, memakai konektor standar, dan biasanya tidak memerlukan lisensi tambahan bagi pengguna Microsoft 365.

**Dataverse** hanya dipakai bila klien memang membutuhkannya (integritas relasional, volume besar, keamanan baris dalam skala besar) dan sudah siap dengan lisensi premium. Selama status eksperimental belum dicabut, perlakukan Dataverse sebagai desain yang perlu diuji, bukan fitur yang sudah jadi.

| Aspek | SharePoint (bawaan) | Dataverse (eksperimental) |
|---|---|---|
| Klaim rilis | Tercakup | Tidak tercakup |
| Penyimpanan data | 14 list dan 1 library | 15 tabel |
| Keamanan | 5 grup SharePoint | 5 security role ditambah Basic User |
| Environment variable | 26 | 11 |
| Lisensi pengguna aplikasi | Standar | Premium untuk setiap pengguna |
| Lisensi pemilik flow | Standar | Premium Power Automate |
| Template pengaturan | `packaging/deployment-settings.template.json` | `packaging/deployment-settings.dataverse.template.json` |

Jangan memakai build gabungan `app/app-spec.md` untuk pilot SharePoint. Begitu tabel Dataverse ada di aplikasi, aplikasi itu menjadi aplikasi premium untuk semua pengguna, walaupun `varDataSource` sedang memilih SharePoint.

## 3. Prasyarat

### 3.1 Yang disiapkan klien

| Prasyarat | Alasannya |
|---|---|
| Tenant Microsoft 365 dengan SharePoint Online, Exchange Online, dan Microsoft Entra ID | Tempat list, email notifikasi, dan direktori |
| Satu site SharePoint berbahasa Inggris, misalnya `https://<tenant>.sharepoint.com/sites/<nama>`, dengan tim implementasi sebagai pemilik | Nama permission level di skrip memakai nama bahasa Inggris |
| Data atasan (manager) terisi di Microsoft Entra ID untuk setiap pemohon | Flow persetujuan mengambil atasan dari direktori; tanpa data ini permohonan berhenti dengan status **Error** |
| Environment Power Platform yang punya database Dataverse | Solution, environment variable, dan connection reference disimpan di Dataverse, juga untuk versi SharePoint |
| Satu akun layanan khusus yang berlisensi dan punya mailbox | Menjadi pemilik semua flow dan connection, serta pengirim notifikasi; dimasukkan ke grup EELP Administrators |
| App registration di Entra ID (public client, izin SharePoint delegated) | Application (client) ID-nya dipakai skrip sebagai `-ClientId`; tidak ada secret |
| Mailbox bersama atau distribution list untuk administrator, Human Resources, Finance, IT service, dan Facilities | Nilai environment variable mailbox |
| Keputusan bisnis: daftar approver Finance, ambang batas klaim per mata uang, lama penyimpanan data tamu | Nilai di file pengaturan |
| Daftar anggota kelima grup EELP | Diisi saat penerapan keamanan |

### 3.2 Yang disiapkan tim implementasi

| Alat | Kegunaan |
|---|---|
| Python 3.11 (hanya pustaka standar) | Menjalankan validator, simulator, dan pemeriksa file pengaturan |
| PowerShell 7 dan modul `PnP.PowerShell` | Menjalankan keempat skrip di `scripts/` |
| Power Apps Studio di browser | Membangun aplikasi dari spesifikasi |
| Power Platform CLI (`pac`) | Hanya untuk versi Dataverse |
| Node.js 20 dan `js-yaml` (opsional) | Pemeriksaan YAML `app/src/` di validator |

### 3.3 Catatan lisensi

Konfirmasi selalu paket lisensi klien dengan panduan lisensi Power Platform terbaru dari Microsoft. Paket ini tidak membeli atau menetapkan lisensi apa pun.

- **SharePoint:** aplikasi dan flow hanya memakai konektor standar (SharePoint, Office 365 Outlook, Office 365 Users). Pengguna dengan paket Microsoft 365 yang mencakup hak pakai Power Apps dan Power Automate umumnya tidak perlu lisensi tambahan.
- **Dataverse:** konektor Dataverse termasuk premium. Setiap pengguna aplikasi perlu Power Apps Premium atau lisensi per aplikasi, dan pemilik flow perlu lisensi Power Automate premium.
- **Kapasitas:** setiap keputusan yang menunggu di flow persetujuan memakan sekitar 96 action per hari. Dengan batas 6.000 permintaan per hari untuk pengguna Microsoft 365, akun layanan sanggup menahan sekitar 50 keputusan yang menunggu bersamaan. Kalau klien punya volume persetujuan lebih besar, bahas lisensi premium untuk akun layanan sejak awal.

## 4. Kontrak konfigurasi penerapan

Semua nilai yang berbeda untuk setiap klien dikumpulkan dalam satu file JSON: file pengaturan penerapan (deployment settings). Dengan begitu, tim tidak perlu mencari nilai yang tersebar di banyak tempat, dan file ini bisa diperiksa otomatis sebelum apa pun dipasang.

### 4.1 Memulai file klien

1. Salin template sesuai sumber data:
   - SharePoint: `packaging/deployment-settings.template.json`
   - Dataverse (eksperimental): `packaging/deployment-settings.dataverse.template.json`
2. Simpan salinannya **di luar repositori**, misalnya di folder proyek klien. File yang sudah terisi berisi alamat mailbox dan connection ID milik klien. Sebagai pengaman, git mengabaikan file `packaging/*.local.json`.
3. Ganti setiap nilai berbentuk `{{...}}` dengan nilai milik klien.
4. Jalankan pemeriksaan:

```
python3 tools/deployment_settings.py check <file-klien>.json
```

Hasilnya `PASSED` atau `FAILED`, lengkap dengan jumlah error dan peringatan. Kode keluar: 0 berarti lolos, 1 berarti ada error, 2 berarti file tidak bisa dibaca. Tambahkan `--strict` kalau peringatan juga harus dianggap gagal, misalnya sebelum serah terima.

File pengaturan **tidak boleh berisi secret**. Connection dibuat dengan masuk langsung (sign-in interaktif) memakai akun layanan, lalu file hanya mencatat connection ID-nya. Pemeriksa menolak kunci yang namanya mengarah ke secret dan nilai yang bentuknya seperti token atau client secret.

### 4.2 Isi file

| Kunci | Diisi dengan | Contoh bentuk |
|---|---|---|
| `dataSource` | `SharePoint` atau `Dataverse`, persis dengan huruf besar-kecilnya | `SharePoint` |
| `environment.displayName` | Nama environment di Power Platform admin center | nama bebas |
| `environment.id` | ID environment | GUID, atau `Default-<GUID tenant>` untuk environment default |
| `environment.url` | URL environment | `https://<org>.crm<n>.dynamics.com/` |
| `sharePoint.siteUrl` | Alamat site EELP (hanya SharePoint) | `https://<tenant>.sharepoint.com/sites/<nama>` |
| `sharePoint.pnpClientId` | Application (client) ID app registration untuk skrip (hanya SharePoint) | GUID |
| `serviceAccount` | User principal name akun layanan | alamat email |
| `securityGroups` atau `securityRoles` | Nama grup SharePoint atau security role Dataverse | sudah terisi di template, jangan diubah |
| `EnvironmentVariables` | Nilai setiap environment variable | lihat bagian 4.3 |
| `ConnectionReferences` | Connection ID untuk setiap connection reference | lihat bagian 4.4 |

`release` dan `settingsFormat` sudah terisi di template dan harus tetap sama. Kalau repositori naik rilis, buat ulang file dari template rilis yang baru.

Nama grup dan role sengaja tidak bisa diganti. Flow dan aplikasi mencari grup berdasarkan nama persis: EELP Employees, EELP Managers, EELP HR, EELP Finance, EELP Administrators (untuk Dataverse: EELP Employee, EELP Manager, EELP HR, EELP Finance, EELP Administrator). Daftar di file ini berfungsi sebagai konfirmasi bahwa nama-nama itu yang akan dibuat.

### 4.3 Environment variable yang wajib diisi

| Schema name | Isinya |
|---|---|
| `eelp_SiteUrl` | Sama dengan `sharePoint.siteUrl` (hanya SharePoint) |
| `eelp_AdministratorEmail` | Mailbox administrator EELP; menerima notifikasi kegagalan dan item berstatus **Error** |
| `eelp_HumanResourcesMailbox` | Mailbox Human Resources; juga ditampilkan kepada pengguna yang belum punya atasan di direktori |
| `eelp_FinanceMailbox` | Mailbox Finance untuk permintaan pembayaran |
| `eelp_FinanceApprovers` | Akun approver Finance, dipisahkan titik koma |
| `eelp_ItServiceMailbox`, `eelp_FacilitiesMailbox` | Penerima tugas onboarding IT dan Facilities |
| `eelp_ApplicationUrl` | Tautan langsung ke aplikasi EELP yang sudah dipublikasikan (`https://apps.powerapps.com/play/...`) |

Nilai bawaan yang perlu dikonfirmasi klien, walaupun sudah terisi:

| Schema name | Nilai bawaan | Yang perlu diputuskan |
|---|---|---|
| `eelp_ExpenseThresholds` | `IDR:500000:15000000;USD:50:1000;EUR:50:1000;SGD:70:1300` | Batas wajib bukti pembayaran dan batas persetujuan Finance per mata uang. Semua mata uang di kolom Currency Code (IDR, USD, EUR, SGD) harus ada |
| `eelp_VisitorRetentionDays` | `30` | Berapa hari setelah kunjungan data pribadi tamu dihapus |
| `eelp_MaxAttachmentMegabytes` | `10` | Ukuran lampiran terbesar; untuk Dataverse maksimal 10 |
| `eelp_ApprovalsCenterUrl` | Tautan Microsoft Approvals | Hanya tampil di Administration; biasanya tidak perlu diubah |

Judul list dan library (`eelp_List...` dan `eelp_LibraryOnboardingDocuments`) harus sama persis dengan judul yang dibuat template. Pemeriksa menolak judul lain, karena skrip dan aplikasi memakai judul tetap.

Semua nilai ditulis sebagai teks, termasuk angka: `"30"`, bukan `30`. Ini mengikuti format file pengaturan Power Platform CLI.

### 4.4 Connection reference

| Logical name | Konektor | Sumber data |
|---|---|---|
| `eelp_SharePointOnline` | SharePoint | SharePoint |
| `eelp_Dataverse` | Microsoft Dataverse | Dataverse |
| `eelp_Office365Outlook` | Office 365 Outlook | Keduanya |
| `eelp_Office365Users` | Office 365 Users | Keduanya |

Buat satu connection untuk setiap reference dengan masuk sebagai akun layanan, lalu salin connection ID-nya ke `ConnectionId`. `ConnectorId` sudah terisi di template; biarkan apa adanya.

Bagian `EnvironmentVariables` dan `ConnectionReferences` memakai nama kunci yang sama dengan file pengaturan Power Platform CLI (`pac solution create-settings`). Kalau nanti solusi diimpor dengan `pac solution import --settings-file`, cukup salin dua bagian itu ke file untuk `pac`.

### 4.5 Arti error dan peringatan

Pemeriksa sengaja ketat. Kunci yang tidak dikenal dianggap error, karena salah ketik nama kunci membuat pengaturan yang dimaksud tidak pernah terisi, padahal filenya terlihat lengkap.

| Temuan | Hasil |
|---|---|
| JSON rusak, kunci ganda, atau kunci tidak dikenal | Error |
| Nilai `{{...}}` atau `<...>` yang belum diganti, juga bila terselip di nilai lain (`https://<tenant>.sharepoint.com/...`), bertumpuk (`<<NAMA>>`), atau berspasi (`{ {NAMA} }`) | Error |
| Spasi di awal atau akhir nilai, tab, baris baru, karakter tak terlihat (zero-width space, byte order mark), atau spasi non-standar (no-break space) | Error: nilai dipakai persis seperti tertulis, dan karakter itu tidak terlihat saat file ditinjau |
| Spasi di dalam `eelp_ExpenseThresholds` atau di sekitar alamat di `eelp_FinanceApprovers` | Error: flow memecah nilai di `;` tanpa membuang spasi |
| Angka yang bukan desimal ASCII biasa (`NaN`, `Infinity`, `1e3`, `1_000`, angka non-ASCII) | Error |
| Alamat email lebih panjang dari batas RFC 5321 (64 karakter sebelum `@`, 254 total) | Error |
| Domain contoh (`example.com`, `example.org`, `example.net`) atau GUID nol semua | Error |
| Nilai site, aplikasi, atau environment referensi milik repositori ini | Error; klien harus memakai nilainya sendiri |
| Environment variable atau connection reference yang hilang, ganda, atau milik sumber data lain | Error |
| Nama grup atau role yang salah, hilang, atau ganda | Error, dengan petunjuk ejaan yang benar bila hanya beda huruf besar-kecil |
| Nilai `dataSource` selain `SharePoint` atau `Dataverse` | Error |
| Format email, URL, GUID, angka, atau ambang batas yang salah | Error |
| Indikasi secret | Error |
| `dataSource` bernilai `Dataverse` | Peringatan: varian eksperimental |
| Alamat email dengan huruf kapital | Peringatan: EELP membandingkan alamat dalam huruf kecil |
| Batas bukti pembayaran lebih tinggi dari batas persetujuan Finance | Peringatan: biasanya salah ketik |

Satu hal yang perlu diingat: pemeriksa tidak menghubungi tenant. Ia tidak bisa memastikan mailbox, site, environment, connection, atau app registration benar-benar ada. Itu dicek pada langkah penerapan.

### 4.6 Menjalankan pengujian pemeriksa

```
python3 tests/test_deployment_settings.py
```

Pengujian ini juga memastikan kedua template di `packaging/` masih sama dengan hasil generator. Kalau `tools/schema.py` berubah, buat ulang template dengan:

```
python3 tools/deployment_settings.py template --data-source SharePoint --out packaging/deployment-settings.template.json
python3 tools/deployment_settings.py template --data-source Dataverse --out packaging/deployment-settings.dataverse.template.json
```

## 5. Penerapan baru (install)

Rincian lengkap dalam bahasa Inggris ada di `docs/packaging-deployment-runbook.md`. Bagian ini merangkumnya untuk administrator klien.

### 5.1 Dulu uji coba, baru sungguhan

Semua langkah penerapan dijalankan lewat satu alat: `tools/deployment_guard.py`. Alat ini sengaja dibuat "penakut":

- **Tanpa `--apply`, tidak ada yang dijalankan.** Alat hanya memeriksa file pengaturan, membaca paket solution (kalau ada), lalu mencetak rencana langkah demi langkah lengkap dengan perintahnya. Tidak ada perintah yang dijalankan, tidak ada file yang ditulis, dan tenant tidak dihubungi sama sekali.
- **Dengan `--apply`, Anda harus mengetik nama environment.** Nama yang diketik harus sama persis dengan `environment.displayName` di file pengaturan, termasuk huruf besar-kecil. Salah satu huruf saja, proses dibatalkan sebelum langkah pertama.
- **File pengaturan yang belum lengkap ditolak.** Kalau masih ada nilai `{{...}}`, domain contoh seperti `example.com`, atau nilai tenant referensi milik repositori ini, alat berhenti dengan `PREFLIGHT FAILED` dan tidak menjalankan apa pun.
- **Langkah manual menunggu Anda.** Langkah yang hanya bisa dikerjakan orang (membangun aplikasi di Studio, memeriksa connection di portal, uji smoke) ditampilkan berurutan. Proses baru lanjut setelah Anda mengetik `done`.
- **Berhenti di kegagalan pertama.** Kalau satu perintah gagal, langkah berikutnya tidak dijalankan, dan Anda tahu persis di langkah mana proses berhenti.

Kode keluar: 0 rencana tercetak atau selesai, 1 pemeriksaan awal gagal, 2 file tidak bisa dibaca, 3 konfirmasi salah atau tidak ada, 4 sebuah langkah gagal atau dihentikan.

Penting untuk diketahui: alat ini baru diuji secara offline dengan executor tiruan (`tests/test_packaging_guards.py`). Belum pernah dijalankan dengan `--apply` terhadap tenant sungguhan.

### 5.2 Pemeriksaan sebelum mulai

1. `python3 tests/validate.py` harus `PASSED`.
2. `python3 tools/deployment_settings.py check <file-klien>.json --strict` harus lolos tanpa error dan peringatan.
3. Kalau memakai paket solution: jalankan solution checker dan gerbangnya (bagian 9).
4. Pastikan `pwsh` (PowerShell 7), modul `PnP.PowerShell`, dan `pac` terpasang.
5. Masuk ke environment klien: `pac auth create --name eelp-<klien> --environment <url-environment>`, lalu cek dengan `pac auth list` bahwa profil yang aktif memang environment klien.
6. Sepakati jendela waktu perubahan dengan klien.

### 5.3 Menjalankan penerapan

```
python3 tools/deployment_guard.py install --settings <file-klien>.json --application-url-after-publish
```

Baca rencananya. Kalau sudah yakin, jalankan perintah yang sama dengan `--apply`. Urutannya:

1. Folder cadangan dibuat (bawaan: `./eelp-backup-<waktu>`, diabaikan git).
2. `pac solution list`: pastikan solution EELP (`EELPFlowsSharePoint` untuk SharePoint, `EELPCore` untuk Dataverse) belum ada. Kalau sudah ada, ini upgrade, bukan install.
3. `Deploy-EELP.ps1` membuat list, library, dan kolom (didahului pemeriksaan `Read-PnPSiteTemplate`).
4. `Set-EELPSecurity.ps1` membuat grup dan hak akses, lalu Anda memasukkan anggota grup (bagian 10).
5. Flow: dengan paket solution, `pac solution import` memakai file pengaturan pac yang dibuat otomatis dari file klien. Untuk SharePoint saat ini paketnya adalah `dist/EELP-Flows-SharePoint_1_3_0_0.zip`: solution unmanaged berisi 13 flow, connection reference, dan environment variable, tanpa aplikasi, dan **belum pernah diimpor ke tenant** (`dist/README.md`). Impor pertama sebaiknya di environment uji. Kalau impor gagal, flow diimpor satu per satu dari `flow/` sesuai `docs/flow-deployment-guide.md`. Flow tidak dinyalakan otomatis saat impor.
6. Flow dinyalakan sesuai urutan di panduan flow.
7. Aplikasi dibangun di Studio (atau dibuka dari paket), dipublikasikan, dan dibagikan ke grup keamanan EELP Employees sebagai User.
8. Tautan aplikasi yang sudah dipublikasikan disalin ke `eelp_ApplicationUrl` (lihat 5.4).
9. Uji smoke (5.5).

### 5.4 Soal tautan aplikasi di penerapan pertama

Ada satu masalah ayam dan telur: `eelp_ApplicationUrl` harus berisi tautan aplikasi yang sudah dipublikasikan, padahal saat penerapan pertama aplikasinya belum ada. Jalan keluarnya: biarkan nilainya `{{APPLICATION_URL}}` dan tambahkan `--application-url-after-publish`. Alat akan menerima satu nilai itu saja, tidak mengirimkannya ke `pac`, lalu menambahkan langkah untuk mengisi tautan setelah aplikasi dipublikasikan. Nilai `{{...}}` lain tetap ditolak, dan opsi ini tidak berlaku untuk upgrade atau rollback.

### 5.5 Uji smoke setelah penerapan

Uji smoke hanya memastikan semua komponen tersambung. Ini bukan uji penerimaan.

| ID | Yang dicek | Lolos bila |
|---|---|---|
| SMOKE-01 | Semua flow EELP | 13 flow **On** dan semua connection tersambung |
| SMOKE-02 | Anggota EELP Administrators membuka EELP | Tidak ada pesan gagal memuat; layar **Administration** menampilkan rilis 1.3.0.0 dan status **Loaded** |
| SMOKE-03 | Jalur persetujuan cuti (LV-01) | Karyawan yang punya saldo cuti mengajukan cuti, atasan menyetujui di **Approvals**; dalam sekitar 15 menit status **Approved** dan satu potongan saldo tercatat **Posted** |
| SMOKE-04 | Jalur persetujuan klaim biaya (EX-01) | Klaim di bawah batas bukti pembayaran disetujui atasan; status **Approved** dan mailbox Finance menerima permintaan pembayaran |
| SMOKE-05 | Jalur persetujuan dokumen (DA-01) | Dokumen diajukan ke folder departemen yang punya aturan Approval Matrix aktif, approver menyetujui; permohonan dan file berstatus **Approved** |
| SMOKE-06 | Saluran kegagalan sepi | Tidak ada item berstatus **Error** dan tidak ada email kegagalan ke mailbox administrator selama SMOKE-03 sampai SMOKE-05 |

Pakai data uji yang sudah disepakati dengan klien, lalu batalkan atau tandai datanya setelah selesai.

## 6. Upgrade

```
python3 tools/deployment_guard.py upgrade --settings <file-klien>.json --installed-version 1.2.0.0 --installed-type unmanaged
```

Versi yang terpasang dibaca dengan `pac solution list`. Aturan yang dijaga alat:

- Upgrade hanya bisa dari rilis 1.2.0.0 ke atas. Site yang masih rilis 1.0 harus menjalankan `scripts/Update-EELPRelease.ps1` dulu.
- Versi yang terpasang harus lebih lama dari rilis repositori. Kalau sama atau lebih baru, itu bukan upgrade.
- Perubahan versi mayor butuh `--allow-major` dan catatan rilis yang menjelaskan migrasinya.
- Paket unmanaged tidak boleh diimpor di atas instalasi managed.

**Cadangan selalu dibuat sebelum perubahan apa pun:**

- instalasi unmanaged: `pac solution export` menyimpan solution yang terpasang ke folder cadangan;
- instalasi managed: solution managed tidak bisa diekspor, jadi Anda wajib menyerahkan paket arsip versi yang terpasang lewat `--previous-package`, dan versinya dicek;
- `pac admin backup` membuat cadangan environment. Tidak semua jenis environment mengizinkan cadangan manual. Kalau ditolak, catat waktu cadangan sistem terakhir dari admin center; khusus SharePoint, jalankan ulang dengan `--no-environment-backup`. Untuk Dataverse opsi itu ditolak;
- snapshot struktur site SharePoint dengan `Get-PnPSiteTemplate` (langkah manual; perintahnya dicetak di rencana).

Sesudah itu: `Deploy-EELP.ps1` dan `Set-EELPSecurity.ps1` (aman dijalankan berulang), impor paket dengan `--stage-and-upgrade` untuk paket managed atau impor ulang flow yang berubah bila tanpa paket, lalu flow dinyalakan dan uji smoke. Khusus dari 1.2 ke 1.3: biarkan run persetujuan lama selesai atau batalkan, lalu hapus connection reference EELP Approvals.

## 7. Rollback

Rollback selalu dimulai dari pertanyaan: **apakah masalahnya bisa diperbaiki maju dalam jendela waktu?** Kalau penyebabnya hanya nilai environment variable atau connection, perbaiki saja. Kalau flow atau aplikasi berperilaku salah dan penyebabnya belum ketemu, atau data mulai tertulis keliru, matikan flow yang bermasalah dulu (data yang sudah ada tetap aman), lalu rollback.

```
python3 tools/deployment_guard.py rollback --settings <file-klien>.json --strategy <strategi> --rollback-to 1.2.0.0 --installed-type unmanaged
```

| Strategi | Kapan dipakai | Catatan data |
|---|---|---|
| `previous-definitions` | SharePoint tanpa paket managed; satu-satunya jalan kembali ke rilis 1.2 (commit `439f554`) | Data SharePoint tetap. List dan kolom baru dari rilis 1.3 dibiarkan; rilis lama mengabaikannya. |
| `reimport-unmanaged` | Instalasi unmanaged dan ada ekspor unmanaged versi sebelumnya | Komponen yang ditambahkan rilis baru tidak ikut terhapus; hapus manual sesuai catatan rilis. |
| `delete-and-reimport-managed` | Instalasi managed versi SharePoint, ada paket managed dan file pengaturan pac versi sebelumnya | Butuh `--allow-solution-delete`. Data list tetap; riwayat run flow dan riwayat versi aplikasi ikut terhapus. Ditolak untuk Dataverse. |
| `restore-environment-backup` | Dataverse, atau instalasi managed tanpa paket versi sebelumnya | Pemulihan menimpa seluruh environment; semua yang ditulis setelah waktu cadangan hilang. List SharePoint tidak termasuk. |

Setelah rollback, jalankan lagi uji smoke untuk rilis yang dipulihkan. Saldo cuti tidak pernah dikoreksi langsung; pakai entri Adjustment di ledger (`MANUAL.md` bagian 8.2).

## 8. Managed, unmanaged, dan nomor versi

Rincian: `docs/packaging-solution-strategy.md`.

**Managed atau unmanaged?** Singkatnya: unmanaged hanya di environment pengembangan milik pemilik repositori; environment uji dan produksi klien mendapat managed. Komponen managed tidak boleh diubah langsung di environment klien, karena perubahan itu membentuk lapisan unmanaged yang menutupi upgrade berikutnya. Selama paket managed belum diekspor (kondisi sekarang), pilot SharePoint memakai solution unmanaged `EELPFlowsSharePoint` dari `dist/` atau flow yang diimpor manual. Nama solution SharePoint tetap `EELPFlowsSharePoint` juga untuk ekspor managed nanti, karena upgrade hanya menggantikan solution dengan nama yang sama. Perlakukan environment itu seperti environment pengembangan dan catat setiap perubahan.

Data SharePoint (list, library, grup) bukan bagian dari solution. Menghapus atau mengganti solution tidak menyentuh data list. Untuk Dataverse lain ceritanya: menghapus solution managed ikut menghapus tabel beserta isinya.

**Nomor versi** terdiri dari empat bagian, mayor.minor.patch.build:

| Bagian | Naik bila | Contoh |
|---|---|---|
| Mayor | Perubahan yang butuh migrasi: list, kolom, atau environment variable diganti nama atau dihapus, tipe kolom berubah, sumber data berubah | Perpindahan rilis 1.0 ke 1.2 (tipe kolom dan nilai pilihan berubah) |
| Minor | Tambahan yang tetap kompatibel: list, kolom, flow, layar, atau environment variable baru | Rilis 1.3.0.0: list Document Acknowledgements, keputusan di Approval Queue |
| Patch | Perbaikan tanpa perubahan skema | Perbaikan ekspresi flow |
| Build | Ekspor ulang rilis yang sama tanpa perubahan fungsi | 1.3.0.1 |

Sumber tunggal versi adalah `SOLUTION_VERSION` di `tools/schema.py`. Tag git rilis berbentuk `v<mayor>.<minor>.<patch>`, misalnya `v1.3.0`. Repositori belum punya tag; baseline rilis 1.2 adalah commit `439f554`. Pemilik bisa memberi tag dengan `git tag v1.2.0 439f554`; tag itu tidak dibuat dalam pekerjaan ini.

## 9. Solution checker

Rincian: `docs/packaging-solution-strategy.md` bagian 5.

**Solution checker belum pernah dijalankan** terhadap solution atau tenant sungguhan dalam pekerjaan ini. Yang sudah diuji hanya gerbang offline-nya, memakai fixture sintetis.

Perintahnya:

```
pac solution check --path <paket-managed>.zip --outputDirectory <folder-rilis>/checker --geo <geo>
python3 tools/solution_checker_gate.py <folder-rilis>/checker/<hasil>.zip --summary-out <folder-rilis>/checker/gate-summary.json
```

Kriteria lolos:

| Tingkat | Impor pilot | Impor produksi (`--strict`) |
|---|---|---|
| Critical | Gagal, tidak bisa dikecualikan | Gagal |
| High | Gagal, kecuali pemilik menerima aturan itu dengan alasan tertulis (`--accept ATURAN=ALASAN`) | Sama |
| Medium | Lolos, tapi setiap temuan ditinjau | Gagal |
| Low, Informational | Lolos | Lolos |
| Tingkat tidak dikenali | Gagal | Gagal |
| Output rusak atau run checker tidak selesai | Kode keluar 2, jalankan ulang | Sama |

`deployment_guard.py --apply --package` menolak jalan tanpa ringkasan gerbang yang berstatus PASS. Simpan hasil checker, ringkasan gerbang (berisi SHA-256 file hasil), versi `pac`, dan daftar aturan yang diterima di folder catatan rilis di luar repositori.

## 10. Peran dan hak akses

Rincian: `docs/packaging-access-matrix.md`.

| Grup | Diberikan kepada | Bisa | Tidak bisa |
|---|---|---|---|
| EELP Employees | Semua pengguna aplikasi, lewat satu grup keamanan Entra ID | Mengajukan dan melihat permohonan sendiri | Melihat permohonan orang lain atau mengubah permohonan setelah dibuat |
| EELP Managers | Atasan, sebagai akun langsung (juga anggota EELP Employees) | Mengajukan karyawan baru, memutuskan tugas persetujuan yang ditujukan kepadanya | Membaca list cuti atau klaim tim secara langsung |
| EELP HR | Staf Human Resources, sebagai akun langsung | Mengelola onboarding, cuti, saldo, tamu, dokumen; memutuskan atas nama approver yang berhalangan | Membaca klaim biaya |
| EELP Finance | Staf Finance, sebagai akun langsung | Mengelola klaim biaya | Membaca list HR |
| EELP Administrators | Beberapa administrator bernama dan akun layanan | Semua | Tidak ada pembatasan, karena itu grupnya harus kecil |

Langkah pemberian akses: masukkan grup keamanan semua pengguna ke EELP Employees, masukkan akun perorangan ke empat grup lainnya (bukan grup bersarang, karena aplikasi hanya mengenali anggota langsung), bagikan aplikasi ke grup keamanan sebagai User, lalu jalankan `Set-EELPSecurity.ps1` sampai hasil verifikasinya bersih. Skrip ini tidak pernah menambah atau menghapus anggota grup.

Pemisahan tugas yang perlu diketahui klien. Ini temuan dari logika flow rilis ini; perilakunya tidak diubah dalam pekerjaan pengemasan:

- Anggota EELP HR dan EELP Administrators bisa mencatat keputusan pada tugas persetujuan mana pun, termasuk permohonan mereka sendiri. Kendalinya: grup tetap kecil, dan tinjauan kuartalan membandingkan Decision By dengan pemohon.
- Approver Finance yang mengajukan klaim sendiri akan menerima tugas Finance untuk klaimnya. Kendalinya: tunjuk minimal dua approver Finance dan sepakati bahwa approver tidak memutuskan klaimnya sendiri.
- EELP Records Manager bisa mengubah item secara langsung. Pemeriksaan integritas EELP Operations Maintenance menandai item **Approved** tanpa keputusan tercatat sebagai **Error**.

**Tamu dan pengguna eksternal:** EELP tidak punya skenario tamu. Tamu kunjungan hanya dicatat sebagai data dan tidak pernah masuk ke aplikasi. Jangan masukkan akun tamu ke grup EELP, jangan bagikan aplikasi ke tamu, dan minta administrator SharePoint klien mematikan berbagi eksternal untuk site EELP.

Untuk Dataverse (eksperimental): lima security role EELP masing-masing digabung dengan Basic User. Detailnya di `docs/packaging-access-matrix.md` bagian 4.

## 11. Penanganan masalah penerapan

Rincian lengkap dengan pola gejala, penyebab, pemeriksaan, dan perbaikan ada di `docs/packaging-troubleshooting.md`. Yang paling sering:

| Gejala | Penyebab paling mungkin | Perbaikan |
|---|---|---|
| `PREFLIGHT FAILED` dengan `unfilled value` | Nilai template belum diganti | Isi semua nilai `{{...}}` lalu periksa ulang |
| Connection reference tidak tersambung saat impor | Connection ID dari environment lain atau dibuat akun lain | Buat connection sebagai akun layanan di environment tujuan, salin ID-nya |
| Flow gagal dinyalakan karena kebijakan | Data policy memisahkan konektor SharePoint dan Office 365 | Administrator klien menaruh ketiga konektor di grup yang sama |
| Pengguna di grup tapi layar operasional tidak muncul | Anggota grup bersarang | Tambahkan akun langsung ke grup |
| Upgrade terpasang tapi perilaku lama tetap | Ada lapisan unmanaged di atas komponen managed | Periksa solution layers, hapus lapisan aktif setelah dicatat |
| Gerbang checker `FAILED` | Ada temuan Critical, High, atau tingkat tidak dikenali | Perbaiki di environment pengembangan, ekspor ulang, jalankan checker lagi |

Contoh pesan dari produk Microsoft di dokumen troubleshooting ditandai sebagai *example wording*. Teks aslinya bisa berbeda per versi dan bahasa, dan tidak ada kode error Microsoft yang dikutip sebagai fakta.

## 12. Uji penerimaan pilot

Uji smoke (bagian 5.5) hanya memastikan semua komponen tersambung. Uji penerimaan adalah tahap ketika klien sendiri membuktikan bahwa EELP bekerja untuk proses mereka, di tenant mereka, dengan akun nyata. Hasil uji inilah yang menjadi dasar tanda tangan penerimaan pilot.

Uji penerimaan belum pernah dijalankan untuk rilis 1.3, karena belum ada tenant tempat EELP rilis ini terpasang. Bagian ini menjelaskan cara menjalankannya nanti.

### 12.1 Persiapan

- Uji smoke SMOKE-01 sampai SMOKE-06 sudah lolos dan lembar tanda tangannya tersimpan (`docs/packaging-owner-checklist.md` langkah O-10).
- Uji dijalankan di environment uji klien, bukan produksi. Environment demo boleh dipakai bila datanya sudah di-reset (bagian 15).
- Siapkan akun uji untuk setiap peran: karyawan, atasannya, atasan dari atasan itu (director, untuk eskalasi dan persetujuan karyawan baru), anggota EELP HR, anggota EELP Finance, dan anggota EELP Administrators. Rantai atasan harus tercatat di Microsoft Entra ID.
- Sepakati dengan klien siapa yang menjalankan setiap uji, siapa yang menilai, dan di mana bukti disimpan.
- Pakai data sintetis yang disepakati. Jangan memakai data karyawan sungguhan.

### 12.2 Paket uji

| Kelompok | Sumber | Isi | Catatan |
|---|---|---|---|
| Flow dengan akun nyata | `docs/flow-deployment-guide.md` bagian 10, baris "Live closing test" | LV-01 (cuti disetujui, satu potongan saldo), LV-03 (run ganda tetap memotong sekali), LV-08 (pembatalan setelah disetujui, satu pengembalian saldo), LV-15 (tidak dijawab 7 hari, eskalasi ke atasan berikutnya), EX-04 (klaim di atas batas Finance: atasan lalu Finance), DA-01 (dokumen disetujui approver dari Approval Matrix) | Bandingkan item di list dengan harapan di `flow/test-cases.json`. LV-15 butuh 7 hari; jadwalkan sejak awal pilot. |
| Aplikasi | Spesifikasi aplikasi bagian 10 (`app/app-spec-sharepoint.md`) | 34 uji: navigasi per peran dan lebar layar, mode gelap, view dan chip filter, drill-down, detail rekaman, cuti, klaim, persetujuan di Approvals (setuju, tolak dengan alasan, delegasi, aksi massal), keputusan HR untuk approver yang berhalangan, flow dimatikan, tamu, onboarding, dokumen dan konfirmasi baca, aset, Administration | Uji 14 di spesifikasi masih menyebut persetujuan di Outlook dan Teams; di rilis 1.3 approver menerima email berisi tautan ke aplikasi dan memutuskan di Approvals. Nilai uji itu menurut perilaku rilis 1.3. |
| Tampilan | `docs/visual-qa-checklist.md` | Pemeriksaan di lebar 390, 800, dan 1366 px, mode siang dan malam | Dijalankan oleh pembangun aplikasi sebelum publikasi, diulang singkat oleh klien |
| Hak akses | `docs/packaging-access-matrix.md` bagian 3 dan 5 | Karyawan tidak bisa membaca permohonan orang lain; HR tidak bisa membaca klaim; Finance tidak bisa membaca list HR | Coba dengan akun uji tiap peran, langsung di list SharePoint, bukan hanya lewat aplikasi |

### 12.3 Kriteria lolos

- Keenam skenario flow dengan akun nyata memberi hasil yang sama dengan harapan di `flow/test-cases.json`.
- Tidak ada uji aplikasi atau hak akses yang gagal dengan dampak pada data, keamanan, atau saldo cuti. Kegagalan seperti itu menghentikan penerimaan sampai diperbaiki dan diuji ulang.
- Temuan kecil (tampilan, teks) boleh diterima dengan catatan, tenggat perbaikan, dan persetujuan tertulis klien.
- Selama uji tidak ada item berstatus **Error** yang penyebabnya belum dijelaskan, dan tidak ada email kegagalan yang tidak terjelaskan di mailbox administrator.

### 12.4 Bukti yang diserahkan

Untuk setiap uji catat: ID uji, tanggal dan jam, akun yang dipakai, hasil (lolos, gagal, tidak berlaku), nomor referensi permohonan, dan tangkapan layar atau ekspor list sebagai bukti. Kumpulkan dalam satu lembar hasil, lampirkan daftar temuan beserta keputusannya, lalu simpan bersama catatan rilis (`docs/packaging-owner-checklist.md` langkah O-11). Lembar hasil yang ditandatangani klien adalah bukti penerimaan pilot.

### 12.5 Daftar periksa penerimaan dan pemeriksanya

Paket uji di bagian 12.2 sudah dituangkan menjadi daftar periksa yang bisa dibaca mesin: `packaging/acceptance-checklist.json`, dengan versi yang mudah dibaca di `docs/packaging-acceptance.md` (bahasa Inggris). Isinya 46 butir (42 wajib, 4 opsional) dalam enam kelompok: instalasi, konfigurasi, hak akses dan peran, jalur smoke dan penerimaan (cuti, klaim, dokumen), data demo dan data uji, serta serah terima. Setiap butir punya ID (misalnya `ACC-PTH-03`), kriteria, cara memeriksa, bukti yang harus disimpan, dan pihak yang bertanggung jawab: `owner` (pemilik EELP di pihak pemasok), `implementer` (tim implementasi), atau `client` (perwakilan dan administrator klien). Semua butir berasal dari dokumen yang sudah ada; tidak ada fitur baru.

Cara memakainya:

1. Salin `packaging/acceptance-results.template.json` ke folder catatan rilis di luar repositori (misalnya `07-acceptance/`).
2. Isi kepala formulir (klien, environment, tanggal mulai dan akhir uji), lalu setiap butir: `result` bernilai `pass`, `fail`, atau `blocked` (huruf kecil), `evidence` berisi nama file bukti, `verifiedBy`, `verifiedOn` (format `YYYY-MM-DD`, di dalam jendela uji), dan `note`. Butir `fail` wajib punya catatan temuan; butir `blocked` wajib punya catatan tentang apa yang menghambat dan siapa yang membukanya. Butir opsional boleh dihapus bila tidak berlaku (tanpa paket solution zip, tanpa environment demo). Teks kriteria tidak boleh diubah; mengubah kriteria berarti permintaan perubahan.
3. Periksa: `python3 tools/acceptance_check.py check <formulir> --summary-out <folder>/acceptance-summary.json`.

| Kode keluar | Hasil | Artinya |
|---|---|---|
| 0 | `PASSED` | Semua butir di formulir `pass`, semua butir wajib ada, tidak ada error; formulir boleh ditandatangani |
| 1 | `FAILED` | Ada butir `fail`; pilot belum diterima sampai diperbaiki dan diuji ulang |
| 2 | `INCOMPLETE` | Tidak ada yang gagal, tetapi ada butir kosong, `blocked`, hilang, atau aturan pengisian dilanggar |
| 3 | `MALFORMED` | File tidak bisa dibaca, bukan JSON, atau bukan formulir hasil EELP; mulai lagi dari templat |

Pemeriksa ini tidak membuka bukti dan tidak menghubungi tenant: ia hanya memastikan catatannya lengkap dan konsisten. Menilai bukti dan menandatangani tetap pekerjaan manusia. Contoh formulir terisi ada di `tests/fixtures/acceptance/`; keduanya **sintetis** (klien fiktif Contoso, tanpa tenant) dan tidak boleh dipakai sebagai bukti. Uji penerimaan untuk rilis 1.3 belum pernah dijalankan.

## 13. Serah terima dan dukungan

Serah terima terjadi setelah uji penerimaan ditandatangani. Tujuannya sederhana: setelah tanggal itu, klien bisa menjalankan EELP sendiri, dan akses tim implementasi dikurangi ke tingkat yang disepakati.

### 13.1 Yang diserahkan

| Item | Isi | Penerima |
|---|---|---|
| Panduan pengguna dan administrator | `MANUAL.md` | Semua pengguna kunci dan EELP Administrators |
| Panduan paket ini dan dokumen pendukung | Panduan ini, `docs/packaging-deployment-runbook.md`, `docs/packaging-access-matrix.md`, `docs/packaging-troubleshooting.md`, `docs/packaging-demo.md` | EELP Administrators |
| Catatan rilis | Folder catatan rilis dari langkah O-11: paket solution, hasil solution checker dan gerbangnya, log impor, ekspor anggota grup, bukti uji smoke dan uji penerimaan | Pemilik EELP di pihak klien |
| File pengaturan penerapan klien | File `.local.json` milik klien. Berisi alamat mailbox dan connection ID, jadi diserahkan lewat saluran yang aman, tidak lewat email terbuka | EELP Administrators |
| Daftar anggota grup EELP | Ekspor anggota kelima grup pada tanggal serah terima | Pemilik data di pihak klien |
| Daftar risiko yang diterima | Celah pemisahan tugas (bagian 10), temuan High yang diterima di solution checker, temuan kecil dari uji penerimaan | Pemilik EELP di pihak klien |

### 13.2 Kepemilikan akun dan komponen

- **Akun layanan** adalah akun milik klien sejak awal. Setelah serah terima, klien mengganti kata sandinya mengikuti kebijakan akun layanan mereka. EELP tidak menyimpan kredensial apa pun.
- **Flow dan connection** dimiliki akun layanan. Tambahkan minimal satu anggota EELP Administrators dari pihak klien sebagai co-owner setiap flow, supaya flow tidak kehilangan pemilik.
- **Aplikasi EELP**: co-owner hanya untuk administrator bernama dari pihak klien.
- **Site SharePoint dan environment**: pemiliknya administrator klien. Akses System Administrator dan pemilik site milik tim implementasi dicabut setelah serah terima, atau dikurangi sesuai kontrak dukungan (`docs/packaging-access-matrix.md` bagian 2).
- **Repositori ini** tetap milik pemilik repositori. Klien menerima salinan dokumen dan paket rilis, bukan akses tulis ke repositori.

### 13.3 Dukungan selama dan setelah pilot

Selama pilot, pembagian tanggung jawab mengikuti tabel di `MANUAL.md` bagian 8.7: EELP Administrators menangani item **Error** dan flow yang gagal, EELP HR menangani saldo cuti dan Approval Matrix, EELP Finance menangani klaim, dan tim identitas IT menjaga data atasan di direktori. Tim implementasi mendampingi dan memperbaiki cacat yang ditemukan.

Batas dukungan setelah pilot ditetapkan di kontrak, bukan di panduan ini. Yang perlu disepakati tertulis sebelum serah terima:

- masa perbaikan cacat setelah penerimaan, dan apa yang dihitung sebagai cacat (perilaku yang berbeda dari spesifikasi dan dokumen rilis ini);
- saluran pelaporan dan waktu tanggap (usulan waktu ada di `MANUAL.md` bagian 8.7);
- apa yang menjadi permintaan perubahan dan dihitung terpisah, misalnya: pindah ke Dataverse, pengguna eksternal, list atau kolom baru, integrasi dengan sistem lain, rilis EELP berikutnya;
- siapa yang menjalankan tinjauan hak akses kuartalan (`MANUAL.md` bagian 8.3).

### 13.4 Daftar periksa serah terima

1. Uji penerimaan ditandatangani (bagian 12.4).
2. Semua item di bagian 13.1 sudah diterima dan tercatat siapa penerimanya.
3. Co-owner flow dan aplikasi dari pihak klien sudah ditambahkan.
4. Akses tim implementasi sudah dikurangi sesuai kontrak, dan klien sudah mengganti kata sandi akun layanan.
5. Jadwal tinjauan hak akses kuartalan pertama sudah ditetapkan.

Butir-butir ini juga ada sebagai `ACC-HND-01` sampai `ACC-HND-08` di daftar periksa penerimaan (bagian 12.5).

### 13.5 Templat lingkup pilot dan catatan serah terima

`docs/packaging-pilot-scope.md` (bahasa Inggris) berisi dua templat. Keduanya hanya templat di repositori: belum ada penawaran yang dikirim atau dipublikasikan, dan tidak ada harga yang ditulis. Semua isian berbentuk `<...>`, termasuk harga, yang ditetapkan sendiri oleh pemilik.

- **Templat lingkup pilot harga tetap** (bagian 1): para pihak, tanggal, harga dan tiga milestone (M1 paket siap: langkah pemilik O-01 sampai O-04 dan O-07; M2 terpasang dan lolos uji smoke; M3 diterima dan diserahterimakan), yang termasuk dan tidak termasuk lingkup, asumsi, tanggung jawab klien, prasyarat, batasan yang dinyatakan apa adanya, prosedur permintaan perubahan, dukungan, dan blok tanda tangan penerimaan yang memakai hasil `tools/acceptance_check.py`.
- **Templat catatan serah terima** (bagian 3): apa yang diserahkan dan kepada siapa, kepemilikan akun dan komponen sejak tanggal serah terima, akses tim implementasi yang dicabut atau dikurangi, risiko yang diterima dan butir terbuka, kontak dukungan, dan tanda tangan.

Batasan yang wajib tetap tertulis di penawaran (bagian 1.7 templat): managed solution belum ada dan pembuatannya adalah langkah pemilik; varian Dataverse masih eksperimental dan tidak ditawarkan; semua alat baru diuji offline; rilis 1.3 belum terpasang di tenant mana pun; empat celah pemisahan tugas diterima sebagai risiko. Jangan menghapus pernyataan ini agar penawaran terlihat lebih kuat; ubah hanya bila faktanya sudah berubah dan buktinya tersimpan.

## 14. Pertanyaan yang sering muncul

Pilot belum berjalan, jadi belum ada pertanyaan nyata dari klien. Daftar di bawah berisi pertanyaan yang hampir pasti muncul berdasarkan batasan rilis ini. Tambahkan pertanyaan klien yang sebenarnya selama pilot.

**Apakah data kami disimpan di server Anda?**
Tidak. EELP bukan layanan SaaS. Semua komponen dan data berada di tenant dan environment milik Anda.

**Apakah kami perlu membeli lisensi tambahan?**
Untuk versi SharePoint, biasanya tidak, karena aplikasi dan flow hanya memakai konektor standar. Yang perlu dicek: kapasitas akun layanan bila ada banyak persetujuan yang menunggu bersamaan (bagian 3.3). Versi Dataverse membutuhkan lisensi premium untuk setiap pengguna. Selalu konfirmasi dengan panduan lisensi Microsoft yang terbaru.

**Kenapa keputusan saya baru terlihat beberapa menit kemudian?**
Flow persetujuan memeriksa Approval Queue setiap 15 menit. Di aplikasi, tugas langsung menampilkan **Decision pending**; status permohonan berubah setelah flow menerapkan keputusan.

**Bisakah kami menyetujui langsung dari Outlook atau Teams?**
Tidak di rilis 1.3. Approver menerima email berisi tautan, lalu memutuskan di layar **Approvals**. Alasannya: keputusan harus melewati pemeriksaan di flow (siapa yang memutuskan, alasan penolakan, delegasi).

**Bisakah nama grup EELP diganti agar sesuai standar kami?**
Tidak. Flow dan aplikasi mencari grup dengan nama persis. Grup keamanan Entra ID Anda sendiri boleh bernama apa saja dan dimasukkan ke EELP Employees.

**Kenapa ada pengguna yang sudah masuk grup tapi tidak melihat layar operasional?**
Hampir selalu karena anggota grup bersarang. Untuk EELP Managers, EELP HR, EELP Finance, dan EELP Administrators, masukkan akun pengguna langsung.

**Apa yang terjadi kalau atasan karyawan belum tercatat di direktori?**
Karyawan tidak bisa mengajukan permohonan yang butuh atasan, dan aplikasi menampilkan mailbox Human Resources sebagai tempat bertanya. Kalau permohonan sudah terkirim, flow menghentikannya dengan status **Error**.

**Mana file aplikasinya (`.msapp`)?**
Belum ada. Aplikasi dibangun di Power Apps Studio dari spesifikasi dan kode YAML, lalu ikut diekspor dalam managed solution oleh pemilik (bagian 16).

**Bolehkah kami memakai versi Dataverse?**
Boleh untuk dicoba di environment uji, tapi versi itu masih eksperimental dan tidak termasuk klaim rilis sampai uji smoke runtime-nya lolos.

**Kalau EELP dicopot, apakah data kami hilang?**
Untuk versi SharePoint, tidak: data ada di list SharePoint dan tidak ikut terhapus bersama solution. Untuk Dataverse, menghapus managed solution ikut menghapus tabel dan isinya (bagian 8).

**Bisakah tamu atau mitra eksternal memakai EELP?**
Tidak dalam pilot ini. Tamu kunjungan hanya dicatat sebagai data. Kebutuhan pengguna eksternal diperlakukan sebagai permintaan perubahan.

**Bisakah kami memasang EELP di environment default?**
Tidak disarankan. Environment default dipakai semua maker di tenant. Pakai environment khusus untuk uji dan produksi. Alat reset demo bahkan menolak environment default sama sekali.

## 15. Lingkungan demo dan reset data demo

Rincian: `docs/packaging-demo.md` (bahasa Inggris). Alat resetnya `tools/demo_reset.py`, yang memanggil `scripts/Reset-EELPDemoData.ps1`.

Lingkungan demo dipakai untuk presentasi dan latihan. Aturannya: demo selalu di environment dan site tersendiri, tidak pernah di environment produksi klien.

### 15.1 Menyiapkan lingkungan demo

1. Buat environment bertipe Sandbox atau Developer yang namanya mengandung kata demo, misalnya `Contoso EELP Demo`, dan site SharePoint yang namanya juga mengandung kata itu, misalnya `.../sites/EELP-Demo`.
2. Siapkan tiga akun demo dengan rantai atasan di Entra ID: karyawan, atasannya, dan atasan dari atasan itu.
3. Isi file pengaturan untuk environment demo dan periksa dengan `tools/deployment_settings.py`.
4. Pasang dengan `tools/deployment_guard.py install` seperti bagian 5.
5. Masukkan akun demo ke grup EELP, muat data contoh dengan `scripts/Import-SampleData.ps1`, lalu jalankan `scripts/Set-EELPSecurity.ps1 -GrantBalanceReaders`.

### 15.2 Data contoh

`scripts/Import-SampleData.ps1` menulis 24 baris fiktif ke 11 list: 2 permohonan karyawan baru, 3 tugas onboarding, 2 permohonan cuti, 2 saldo cuti, 1 transaksi ledger, 3 aset, 2 penugasan aset, 2 tamu, 2 klaim biaya, 2 permohonan persetujuan dokumen, dan 3 aturan Approval Matrix. Approval Queue, Document Acknowledgements, Operations Counters, dan library Onboarding Documents tidak diisi; isinya muncul saat aplikasi dan flow dipakai.

Satu hal yang sering membingungkan saat demo: list permohonan hanya mengizinkan pemohon membaca item yang mereka buat sendiri. Data contoh dibuat oleh akun yang menjalankan skrip, jadi akun karyawan demo tidak melihatnya sebagai permohonan sendiri. Untuk demo dari sudut pandang karyawan, buat permohonan baru di aplikasi dengan akun karyawan demo.

### 15.3 Reset sebelum demo berikutnya

```
python3 tools/demo_reset.py --settings <demo>.local.json --demo-user-email <karyawan> --demo-manager-email <atasan> --demo-director-email <director>
```

Tanpa `--apply`, alat hanya mencetak rencana. Dengan `--apply`, Anda harus mengetik `RESET <environment display name>`, misalnya `RESET Contoso EELP Demo`, persis sama. Urutannya: folder cadangan dibuat, Anda memastikan tipe environment di admin center, mematikan ke-13 flow, lalu `scripts/Reset-EELPDemoData.ps1` mengekspor semua list ke CSV dan memindahkan itemnya ke recycle bin. Folder di Onboarding Documents, list, kolom, dan hak akses tidak disentuh. Setelah itu data contoh dimuat ulang, hak akses diterapkan ulang, flow dinyalakan lagi, dan SMOKE-01 serta SMOKE-02 dicek.

### 15.4 Pengaman supaya reset tidak pernah menyentuh produksi

- Nama environment dan nama site **wajib** mengandung salah satu kata demo sebagai kata tersendiri: `demo`, `dev`, `development`, `test`, `testing`, `sandbox`.
- Nama environment, nama site, label host URL environment, dan label host tenant SharePoint **tidak boleh** mengandung `prod`, `live`, atau `prd` di posisi mana pun. Larangan ini menang atas kata demo, jadi `Demo Prod` atau `Go-Live Demo` tetap ditolak.
- Nama tanpa kata demo dan tanpa kata produksi dianggap ambigu dan ditolak, misalnya `Contoso EELP Pilot` atau `EELP UAT`.
- Environment default selalu ditolak, apa pun namanya. Versi Dataverse juga ditolak karena tidak punya data contoh.
- Skrip PowerShell mengulang pemeriksaan nama site, meminta nama site diketik ulang (`-ConfirmSiteName`), memeriksa judul site setelah masuk, dan memastikan site itu punya list Approval Queue.
- Item dipindahkan ke recycle bin, bukan dihapus permanen, dan semua list diekspor ke CSV lebih dulu.

Aturan ini sengaja ketat. Kalau nama sah ditolak, ganti nama environment atau site-nya, jangan longgarkan aturannya. Cek sebuah nama dengan `python3 tools/demo_reset.py classify "<nama>"`. Satu hal yang tidak bisa dicek alat: tipe environment. Itu sebabnya langkah DRS-02 meminta Anda memastikannya sendiri di admin center.

Status: alat reset baru diuji offline (`tests/test_demo_reset.py`). Skrip PowerShell-nya belum pernah dijalankan karena PowerShell tidak tersedia di lingkungan penulisan.

## 16. Langkah yang hanya bisa dikerjakan pemilik

Rincian klik, perintah, dan bukti per langkah: `docs/packaging-owner-checklist.md` (bahasa Inggris). Semua langkah di bawah membutuhkan orang yang masuk ke tenant dengan hak yang cukup, jadi tidak bisa dikerjakan dari repositori ini. **Tidak satu pun langkah ini dikerjakan dalam pekerjaan pengemasan**, dan tidak ada yang dipublikasikan.

| Langkah | Yang dikerjakan pemilik | Bukti yang disimpan |
|---|---|---|
| O-01 | Memasukkan aplikasi EELP ke solution `EELPFlowsSharePoint` di environment pengembangan | Daftar objek solution: aplikasi, 13 flow, 3 connection reference, 26 environment variable |
| O-02 | Menetapkan versi 1.3.0.0 dan mengekspor managed solution (serta satu ekspor unmanaged sebagai cadangan sumber) | Kedua file zip, SHA-256, tangkapan layar panel ekspor |
| O-03 | Menjalankan solution checker sungguhan | File hasil checker apa adanya, versi `pac` |
| O-04 | Memasukkan hasil checker ke `tools/solution_checker_gate.py` | `gate-summary.json` berstatus PASS, aturan yang diterima beserta alasannya |
| O-05 | Membuat connection sebagai akun layanan di environment tujuan | Tangkapan layar daftar connection berstatus Connected |
| O-06 | Mengisi file pengaturan: environment variable dan connection reference | Hasil pemeriksa `PASSED` |
| O-07 | Mengimpor ke environment demo atau uji yang bersih lewat `tools/deployment_guard.py`, memeriksa connection reference dan environment variable, menyalakan flow, membagikan aplikasi | Log dry run dan apply, hasil `pac solution list`, tangkapan layar |
| O-08 | Memasukkan anggota grup dan menetapkan role | Ekspor anggota grup, hasil verifikasi `Set-EELPSecurity.ps1` |
| O-09 | Memuat data demo (hanya di environment demo) | Output `Import-SampleData.ps1` |
| O-10 | Uji smoke dan tanda tangan | Bukti per item SMOKE, lembar tanda tangan |
| O-11 | Menyimpan semua artefak di folder catatan rilis di luar repositori | Struktur folder dan berkasnya |

## 17. Glosarium

| Istilah | Artinya di panduan ini |
|---|---|
| **pilot harga tetap** | Proyek implementasi dengan lingkup dan harga yang disepakati di awal; EELP dipasang di tenant klien, bukan disewakan sebagai layanan |
| **tenant** | Organisasi Microsoft 365 milik klien, lengkap dengan direktori, SharePoint, dan Exchange |
| **environment** | Wadah Power Platform tempat aplikasi, flow, solution, environment variable, dan connection reference disimpan |
| **environment default** | Environment bawaan yang otomatis ada di setiap tenant dan dipakai semua maker; tidak dipakai untuk EELP |
| **solution** | Paket Power Platform yang membawa aplikasi, flow, environment variable, dan connection reference dari satu environment ke environment lain |
| **managed / unmanaged** | Managed: paket terkunci untuk environment uji dan produksi. Unmanaged: paket yang masih bisa diubah, hanya untuk pengembangan (bagian 8) |
| **connection** | Sambungan login ke sebuah konektor (misalnya SharePoint) milik satu akun di satu environment |
| **connection reference** | Penunjuk di dalam solution yang menghubungkan flow ke sebuah connection |
| **environment variable** | Nilai konfigurasi per environment, misalnya mailbox Finance atau ambang batas klaim |
| **file pengaturan penerapan** | File JSON berisi semua nilai milik klien (bagian 4), diperiksa dengan `tools/deployment_settings.py` |
| **akun layanan** | Akun khusus milik klien yang memiliki semua flow dan connection serta mengirim notifikasi |
| **dry run** | Mode bawaan alat-alat paket ini: memeriksa dan mencetak rencana tanpa menjalankan apa pun |
| **konfirmasi ketik** | Teks yang harus diketik persis sebelum `--apply` dijalankan: nama environment untuk penerapan, `RESET <nama environment>` untuk reset demo |
| **solution checker** | Pemeriksa kualitas solution dari Microsoft; hasilnya dinilai oleh gerbang offline `tools/solution_checker_gate.py` |
| **gerbang (gate)** | Pemeriksaan yang memutuskan lolos atau gagal sebelum langkah berikutnya boleh berjalan |
| **uji smoke** | Uji singkat setelah penerapan yang memastikan semua komponen tersambung (SMOKE-01 sampai SMOKE-06) |
| **uji penerimaan** | Uji oleh klien dengan akun nyata yang menjadi dasar penerimaan pilot (bagian 12) |
| **reset demo** | Mengosongkan list di site demo lalu memuat ulang data contoh (bagian 15) |
| **recycle bin** | Tempat item SharePoint yang dihapus disimpan sementara dan bisa dipulihkan (93 hari secara bawaan) |
| **catatan rilis** | Folder di luar repositori berisi paket, hasil checker, log, dan bukti uji untuk satu rilis |
| **langkah pemilik (OWNER)** | Langkah yang hanya bisa dikerjakan orang yang masuk ke tenant (bagian 16) |
