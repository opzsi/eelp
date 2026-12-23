# Panduan Paket Implementasi EELP

Rilis 1.3.0.0. Panduan ini untuk tim implementasi yang memasang EELP di tenant Microsoft 365 milik klien sebagai pilot implementasi dengan harga tetap. Isinya: apa saja yang ada di paket, apa yang harus disiapkan klien, dan bagaimana mengisi serta memeriksa file konfigurasi penerapan.

Status dokumen: bagian 1 sampai 4 sudah lengkap. Bagian 5 sampai 9 sudah punya kerangka dan akan dilengkapi pada tahap berikutnya, setelah paket solusi diekspor dan langkah penerapannya diuji. Daftar komponen yang lengkap ada di `docs/packaging-inventory.md` (bahasa Inggris); panduan ini merangkumnya dan tidak menggantikannya.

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

## 5. Langkah penerapan

Dilengkapi pada tahap berikutnya. Bagian ini akan berisi urutan penerapan di tenant klien: validasi repositori, gerbang `Read-PnPSiteTemplate`, `Deploy-EELP.ps1`, `Set-EELPSecurity.ps1`, connection dan environment variable, impor flow dalam urutan yang benar, pembangunan aplikasi di Studio, dan publikasi. Sampai bagian ini selesai, ikuti bagian Deployment di `README.md`, `docs/flow-deployment-guide.md`, dan `docs/studio-build-checklist.md`.

## 6. Uji penerimaan pilot

Dilengkapi pada tahap berikutnya: skenario uji dengan akun nyata, kriteria lolos, dan bukti yang diserahkan kepada klien. Rujukan sementara: `docs/flow-deployment-guide.md` bagian 10, bagian 10 spesifikasi aplikasi, dan `docs/visual-qa-checklist.md`.

## 7. Serah terima dan dukungan

Dilengkapi pada tahap berikutnya: dokumen yang diserahkan, kepemilikan akun layanan dan flow, serta batas dukungan selama dan setelah pilot. Rujukan sementara: `MANUAL.md` bagian 8.7.

## 8. Rollback

Dilengkapi pada tahap berikutnya. Rujukan sementara: `MANUAL.md` bagian 8.6 dan `docs/flow-deployment-guide.md` bagian 13.

## 9. Pertanyaan yang sering muncul

Dilengkapi pada tahap berikutnya, berdasarkan pertanyaan klien selama pilot.
