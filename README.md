# ចម្រៀង DL Desktop — YouTube Music Downloader (Windows)

កម្មវិធីកុំព្យូទ័រ **Windows 10/11** បង្កើតដោយ **Python + PySide6 (Qt 6)** + **yt-dlp** + **FFmpeg** (បង្ហាញអក្សរខ្មែរបានច្បាស់ស្អាត 100% តាម HarfBuzz/DirectWrite)។

## មុខងារសំខាន់ៗ (Features)
- **ស្វែងរកលឿន (~0.3 វិនាទី):** ប្រើ YouTube Music InnerTube API ជាមួយ live suggestions (~0.05s) និង LRU cache + fallback ទៅ `yt-dlp`។
- **បទទោល និង Playlist ទាំងមូល:** បិទភ្ជាប់ Link (`music.youtube.com`, `youtube.com`, `youtu.be`) ហើយអាចជ្រើសរើសបទក្នុង Playlist មុនទាញយក។
- **Format & Quality:** គាំទ្រ **MP3, M4A, FLAC, OPUS** និង Bitrate (`Best`, `320k`, `256k`, `192k`, `128k`)។
- **រូបគម្រប Album (1:1) & Metadata:** កាត់គម្របជាការ៉េ (1:1) ដោយផ្ទាល់តាម yt-dlp Python API (គ្មាន Error `Filter not found` ទេ!) និងភ្ជាប់ Metadata ពេញលេញ។
- **Auto Light / Dark Background:** ប្តូរផ្ទៃកម្មវិធី **ភ្លឺ/ងងឹត** ដោយស្វ័យប្រវត្តិតាមការកំណត់ Windows 10/11 (អាចប្តូរដោយដៃក្នុង Settings)។
- **បណ្ណាល័យ & Mini Audio Player:** ចាក់ស្តាប់ MP3/M4A/FLAC/OPUS ផ្ទាល់ក្នុងកម្មវិធី បើកថតឯកសារ (`Show in Folder`) និងលុបឯកសារ។
- **2 ភាសា:** ភាសាខ្មែរ (លំនាំដើម) និង English។
- **FFmpeg ភ្ជាប់ស្រាប់ (Portable Bundle):** ពន្លា `.zip` ហើយចុច **`ChomriengDL.exe`** ប្រើបានភ្លាម មិនបាច់ដំឡើង Python ឬ FFmpeg ទេ!

## របៀបប្រើ (Windows)
1. ទាញយក `ChomriengDL-Windows-x64.zip` ពី **GitHub Releases** ឬ **Google Drive**។
2. Right-click -> **Extract All...**
3. ចុចពីរដងលើ **`ChomriengDL.exe`** (ប្រសិនបើ Windows SmartScreen សួរ ចុច **More info** -> **Run anyway**)។

## របៀប Build ដោយខ្លួនឯង (Developers)
```bat
build_windows.bat
```
ឬរត់ផ្ទាល់តាម Python៖
```bash
pip install -r requirements.txt
python main.py
```
