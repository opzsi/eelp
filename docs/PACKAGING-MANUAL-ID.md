# Panduan Paket Implementasi EELP

Rilis 1.3.0.0. Panduan ini untuk tim implementasi yang memasang EELP di tenant Microsoft 365 milik klien sebagai pilot implementasi dengan harga tetap. Isinya: apa saja yang ada di paket, apa yang harus disiapkan klien, dan bagaimana mengisi serta memeriksa file konfigurasi penerapan.

Status dokumen: bagian 1 sampai 11 sudah ditulis. Bagian 12 sampai 14 masih kerangka dan akan dilengkapi pada tahap berikutnya. Langkah di bagian 5 sampai 11 belum pernah dijalankan di tenant mana pun; semuanya baru diuji secara offline (lihat bagian 5.1). Daftar komponen yang lengkap ada di `docs/packaging-inventory.md` (bahasa Inggris); panduan ini merangkumnya dan tidak menggantikannya.

Aturan bahasa sama dengan `MANUAL.md`: label antarmuka, nilai status, nama file, dan nama objek platform (flow, list, library, environment, environment variable, connection reference, solution) ditulis apa adanya dalam bahasa Inggris.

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
| Skrip PowerShell | Penerapan template, keamanan, migrasi rilis lama, data contoh | Siap dipakai |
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
| Nilai `{{...}}` atau `<...>` yang belum diganti | Error |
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

Dilengkapi pada tahap berikutnya: skenario uji dengan akun nyata, kriteria lolos, dan bukti yang diserahkan kepada klien. Rujukan sementara: `docs/flow-deployment-guide.md` bagian 10, bagian 10 spesifikasi aplikasi, dan `docs/visual-qa-checklist.md`. Uji smoke di bagian 5.5 bukan pengganti uji penerimaan.

## 13. Serah terima dan dukungan

Dilengkapi pada tahap berikutnya: dokumen yang diserahkan, kepemilikan akun layanan dan flow, serta batas dukungan selama dan setelah pilot. Rujukan sementara: `MANUAL.md` bagian 8.7 dan `docs/packaging-access-matrix.md` bagian 2 (peran yang dikurangi setelah serah terima).

## 14. Pertanyaan yang sering muncul

Dilengkapi pada tahap berikutnya, berdasarkan pertanyaan klien selama pilot.
