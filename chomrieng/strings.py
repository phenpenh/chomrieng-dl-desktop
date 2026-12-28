from __future__ import annotations

from dataclasses import dataclass

from .models import AppLanguage


@dataclass(frozen=True)
class AppStrings:
    app_title: str
    app_subtitle: str
    tab_search: str
    tab_queue: str
    tab_library: str
    tab_settings: str
    search_placeholder: str
    paste_link: str
    clear: str
    filter_songs: str
    filter_playlists: str
    search_button: str
    searching: str
    search_empty_title: str
    search_empty_subtitle: str
    search_history_title: str
    clear_history: str
    quick_tips_title: str
    quick_tip_1: str
    quick_tip_2: str
    quick_tip_3: str
    no_results: str
    download: str
    download_all: str
    select_all: str
    deselect_all: str
    already_downloaded: str
    skip_duplicates: str
    audio_format: str
    audio_quality: str
    meta_title_label: str
    meta_artist_label: str
    meta_album_label: str
    embed_cover_art: str
    crop_square: str
    embed_metadata: str
    fetch_lyrics: str
    playlist_subfolder: str
    number_playlist_tracks: str
    clipboard_watch: str
    close_to_tray: str
    cookies_title: str
    cookies_file_label: str
    cookies_browser_label: str
    cookies_none: str
    choose_file: str
    clear_cookies: str
    start_download: str
    cancel: str
    retry: str
    remove: str
    delete: str
    open_folder: str
    reveal_file: str
    browse_folder: str
    view_lyrics: str
    no_lyrics_found: str
    library_search_placeholder: str
    queue_empty_title: str
    queue_empty_subtitle: str
    clear_completed: str
    status_queued: str
    status_downloading: str
    status_converting: str
    status_completed: str
    status_failed: str
    status_cancelled: str
    library_empty_title: str
    library_empty_subtitle: str
    confirm_delete_title: str
    confirm_delete_body: str
    save_folder_label: str
    concurrent_downloads_label: str
    concurrent_downloads_unit: str
    settings_defaults: str
    settings_metadata: str
    settings_automation: str
    settings_app: str
    settings_engine: str
    settings_backup: str
    export_backup: str
    import_backup: str
    backup_exported: str
    backup_imported: str
    check_updates: str
    checking_updates: str
    up_to_date: str
    update_available: str
    language_label: str
    theme_mode_label: str
    theme_auto: str
    theme_light: str
    theme_dark: str
    ffmpeg_ready: str
    ffmpeg_missing: str
    deno_ready: str
    deno_missing: str
    version_label: str
    about_desc: str
    lossless_note: str
    playlist_title: str
    loading_playlist: str
    error_occurred: str
    clipboard_empty: str
    clipboard_detected: str
    added_toast: str
    added_playlist_toast: str
    skipped_duplicates_toast: str
    tracks_count: str
    download_selected: str
    tray_show: str
    tray_quit: str


KHMER = AppStrings(
    app_title="ចម្រៀង DL",
    app_subtitle="YouTube Music Downloader",
    tab_search="ស្វែងរក",
    tab_queue="ទាញយក",
    tab_library="បណ្ណាល័យ",
    tab_settings="ការកំណត់",
    search_placeholder="ស្វែងរកបទចម្រៀង ឬបិទភ្ជាប់ Link YouTube Music...",
    paste_link="បិទភ្ជាប់ Link",
    clear="សម្អាត",
    filter_songs="បទចម្រៀង",
    filter_playlists="Playlist / Album",
    search_button="ស្វែងរក",
    searching="កំពុងស្វែងរក...",
    search_empty_title="ស្វែងរកបទចម្រៀង YouTube Music",
    search_empty_subtitle="វាយឈ្មោះបទចម្រៀង អ្នកចម្រៀង ឬអូសទម្លាក់/បិទភ្ជាប់ Link YouTube Music ដើម្បីទាញយក។",
    search_history_title="ប្រវត្តិស្វែងរកថ្មីៗ",
    clear_history="លុបប្រវត្តិ",
    quick_tips_title="គន្លឹះប្រើប្រាស់រហ័ស",
    quick_tip_1="ស្វែងរកលឿនផ្ទាល់ (~0.3s) + Suggestions + បិទភ្ជាប់ Link (~0.02s)",
    quick_tip_2="អាចអូសទម្លាក់ (Drag & Drop) Link ចូលកម្មវិធីបានភ្លាម",
    quick_tip_3="ទាញយកព្រមគ្នា 1–5 បទ, ភ្ជាប់រូបគម្រប 1:1, Metadata & Lyrics .lrc",
    no_results="រកមិនឃើញលទ្ធផលទេ សូមសាកល្បងពាក្យផ្សេង។",
    download="ទាញយក",
    download_all="ទាញយកទាំងអស់",
    select_all="ជ្រើសទាំងអស់",
    deselect_all="ដកទាំងអស់",
    already_downloaded="✓ មានរួចហើយ",
    skip_duplicates="រំលងបទដែលមានរួចហើយ (Skip duplicates)",
    audio_format="ប្រភេទឯកសារ (Format)",
    audio_quality="គុណភាពសំឡេង (Bitrate)",
    meta_title_label="ចំណងជើងបទ (Title)",
    meta_artist_label="អ្នកចម្រៀង (Artist)",
    meta_album_label="Album",
    embed_cover_art="ភ្ជាប់រូបគម្រប Album",
    crop_square="កាត់រូបគម្របជាការ៉េ (1:1)",
    embed_metadata="ភ្ជាប់ព័ត៌មានបទចម្រៀង (Metadata)",
    fetch_lyrics="ទាញយកទំនុកច្រៀងស្វ័យប្រវត្តិ (.lrc ពី LRCLIB)",
    playlist_subfolder="រក្សាទុក Playlist ក្នុងថតដាច់ដោយឡែក",
    number_playlist_tracks="ដាក់លេខរៀងបទក្នុង Playlist (01 - ...)",
    clipboard_watch="តាមដាន Clipboard (លោតសួរពេល Copy Link)",
    close_to_tray="បិទទៅ System Tray (បន្តទាញយកនៅ Background)",
    cookies_title="Cookies (សម្រាប់ Private / Age-restricted / Bot check)",
    cookies_file_label="ឯកសារ cookies.txt",
    cookies_browser_label="ឬទាញពី Browser",
    cookies_none="មិនប្រើ",
    choose_file="ជ្រើសឯកសារ",
    clear_cookies="សម្អាត",
    start_download="ចាប់ផ្តើមទាញយក",
    cancel="បោះបង់",
    retry="ព្យាយាមម្តងទៀត",
    remove="ដកចេញ",
    delete="លុប",
    open_folder="បើកថតឯកសារ",
    reveal_file="បង្ហាញឯកសារ",
    browse_folder="ជ្រើសថត",
    view_lyrics="ទំនុកច្រៀង",
    no_lyrics_found="រកមិនឃើញទំនុកច្រៀងសម្រាប់បទនេះទេ។",
    library_search_placeholder="ស្វែងរកក្នុងបណ្ណាល័យ...",
    queue_empty_title="មិនទាន់មានបទកំពុងទាញយកទេ",
    queue_empty_subtitle="ស្វែងរកបទចម្រៀង ឬបិទភ្ជាប់ Link នៅផ្ទាំងស្វែងរក ដើម្បីចាប់ផ្តើម។",
    clear_completed="សម្អាតបទដែលបានបញ្ចប់",
    status_queued="កំពុងរង់ចាំ...",
    status_downloading="កំពុងទាញយក",
    status_converting="កំពុងបម្លែងសំឡេង...",
    status_completed="បានបញ្ចប់",
    status_failed="បរាជ័យ",
    status_cancelled="បានបោះបង់",
    library_empty_title="បណ្ណាល័យទទេ",
    library_empty_subtitle="បទចម្រៀងដែលទាញយករួច នឹងបង្ហាញនៅទីនេះ ហើយអាចចាក់ស្តាប់ភ្លាមៗបាន។",
    confirm_delete_title="លុបបទចម្រៀង?",
    confirm_delete_body="តើអ្នកពិតជាចង់លុបឯកសារបទចម្រៀងនេះចេញពីកុំព្យូទ័រមែនទេ?",
    save_folder_label="ទីតាំងរក្សាទុក",
    concurrent_downloads_label="ចំនួនទាញយកព្រមគ្នា",
    concurrent_downloads_unit="{n} បទ/ម្តង",
    settings_defaults="ការកំណត់លំនាំដើម & ថតឯកសារ",
    settings_metadata="គម្រប Album, Metadata & ទំនុកច្រៀង",
    settings_automation="ស្វ័យប្រវត្តិកម្ម & System Tray",
    settings_app="ភាសា និងផ្ទៃកម្មវិធី",
    settings_engine="ម៉ាស៊ីនទាញយក & ធ្វើបច្ចុប្បន្នភាព",
    settings_backup="បម្រុងទុក (Backup Export / Import)",
    export_backup="នាំចេញ (.json)",
    import_backup="នាំចូល (.json)",
    backup_exported="បាននាំចេញ Backup ជោគជ័យ",
    backup_imported="បាននាំចូល {count} បទពី Backup",
    check_updates="ពិនិត្យ Update ថ្មី (GitHub)",
    checking_updates="កំពុងពិនិត្យ...",
    up_to_date="អ្នកកំពុងប្រើជំនាន់ចុងក្រោយហើយ (v{ver})",
    update_available="មានជំនាន់ថ្មី v{ver}! ចុចដើម្បីបើកទំព័រទាញយក។",
    language_label="ភាសាកម្មវិធី",
    theme_mode_label="ផ្ទៃកម្មវិធី (Background)",
    theme_auto="Auto (តាម Windows)",
    theme_light="ភ្លឺ (Light)",
    theme_dark="ងងឹត (Dark)",
    ffmpeg_ready="FFmpeg រួចរាល់",
    ffmpeg_missing="រកមិនឃើញ FFmpeg",
    deno_ready="Deno JS រួចរាល់",
    deno_missing="មិនមាន Deno",
    version_label="ជំនាន់ 1.1.0 Desktop",
    about_desc="បង្កើតឡើងដោយ Python, PySide6 (Qt 6), yt-dlp, Deno, mutagen និង FFmpeg — គាំទ្រ MP3, M4A, FLAC, OPUS, Lyrics .lrc, Cookies និង Auto Theme។",
    lossless_note="FLAC រក្សាគុណភាពដើមដោយស្វ័យប្រវត្តិ (មិនកំណត់ Bitrate ទេ)",
    playlist_title="បទចម្រៀងក្នុង Playlist",
    loading_playlist="កំពុងទាញព័ត៌មាន Playlist...",
    error_occurred="មានបញ្ហាកើតឡើង",
    clipboard_empty="មិនមានអត្ថបទ ឬ Link ក្នុង Clipboard ទេ",
    clipboard_detected="រកឃើញ Link YouTube Music ក្នុង Clipboard!",
    added_toast='បានបន្ថែម "{title}" ទៅបញ្ជីទាញយក',
    added_playlist_toast="បានបន្ថែម {count} បទ ទៅបញ្ជីទាញយក",
    skipped_duplicates_toast="បានរំលង {count} បទដែលមានរួចហើយ",
    tracks_count="{count} បទ",
    download_selected="ទាញយក ({count} បទ)",
    tray_show="បើក ចម្រៀង DL",
    tray_quit="ចាកចេញ",
)

ENGLISH = AppStrings(
    app_title="Chomrieng DL",
    app_subtitle="YouTube Music Downloader",
    tab_search="Search",
    tab_queue="Queue",
    tab_library="Library",
    tab_settings="Settings",
    search_placeholder="Search songs or paste YouTube Music URL...",
    paste_link="Paste Link",
    clear="Clear",
    filter_songs="Songs",
    filter_playlists="Playlists",
    search_button="Search",
    searching="Searching...",
    search_empty_title="Search YouTube Music",
    search_empty_subtitle="Search by song title, artist, or drag/paste any YouTube Music URL to download.",
    search_history_title="Recent Searches",
    clear_history="Clear History",
    quick_tips_title="Quick Tips",
    quick_tip_1="Instant search (~0.3s) + live suggestions + paste link (~0.02s)",
    quick_tip_2="Drag & drop YouTube Music links right onto the window",
    quick_tip_3="1–5 parallel downloads, square 1:1 art, metadata & .lrc lyrics",
    no_results="No results found. Try a different keyword.",
    download="Download",
    download_all="Download All",
    select_all="Select All",
    deselect_all="Deselect All",
    already_downloaded="✓ Downloaded",
    skip_duplicates="Skip duplicates already in Library",
    audio_format="Audio Format",
    audio_quality="Audio Quality (Bitrate)",
    meta_title_label="Title",
    meta_artist_label="Artist",
    meta_album_label="Album",
    embed_cover_art="Embed Album Cover Art",
    crop_square="Crop Cover to Square (1:1)",
    embed_metadata="Embed Metadata Tags",
    fetch_lyrics="Auto-download synced lyrics (.lrc via LRCLIB)",
    playlist_subfolder="Save playlists in their own subfolder",
    number_playlist_tracks="Prefix playlist tracks with numbers (01 - ...)",
    clipboard_watch="Watch clipboard (prompt when copying YouTube links)",
    close_to_tray="Minimize to System Tray on close",
    cookies_title="Cookies (for Private / Age-restricted / Bot check)",
    cookies_file_label="cookies.txt file",
    cookies_browser_label="Or read from browser",
    cookies_none="None",
    choose_file="Choose File",
    clear_cookies="Clear",
    start_download="Start Download",
    cancel="Cancel",
    retry="Retry",
    remove="Remove",
    delete="Delete",
    open_folder="Open Folder",
    reveal_file="Show in Folder",
    browse_folder="Browse",
    view_lyrics="Lyrics",
    no_lyrics_found="No lyrics found for this track.",
    library_search_placeholder="Filter downloaded songs...",
    queue_empty_title="Download queue is empty",
    queue_empty_subtitle="Search for a song or paste a link in Search to start downloading.",
    clear_completed="Clear Completed",
    status_queued="Queued...",
    status_downloading="Downloading",
    status_converting="Converting audio...",
    status_completed="Completed",
    status_failed="Failed",
    status_cancelled="Cancelled",
    library_empty_title="No downloaded songs yet",
    library_empty_subtitle="Downloaded tracks appear here with cover art and built-in playback.",
    confirm_delete_title="Delete track?",
    confirm_delete_body="Remove this song file from your computer?",
    save_folder_label="Save Location",
    concurrent_downloads_label="Simultaneous Downloads",
    concurrent_downloads_unit="{n} at a time",
    settings_defaults="Defaults & Folders",
    settings_metadata="Cover Art, Metadata & Lyrics",
    settings_automation="Automation & System Tray",
    settings_app="Language & Appearance",
    settings_engine="Engine & App Updates",
    settings_backup="Backup (Export / Import)",
    export_backup="Export (.json)",
    import_backup="Import (.json)",
    backup_exported="Backup exported successfully",
    backup_imported="Imported {count} tracks from backup",
    check_updates="Check for Updates (GitHub)",
    checking_updates="Checking...",
    up_to_date="You are on the latest version (v{ver})",
    update_available="New version v{ver} available! Opening releases page.",
    language_label="App Language",
    theme_mode_label="Appearance (Background)",
    theme_auto="Auto (System)",
    theme_light="Light",
    theme_dark="Dark",
    ffmpeg_ready="FFmpeg ready",
    ffmpeg_missing="FFmpeg not found",
    deno_ready="Deno JS ready",
    deno_missing="Deno missing",
    version_label="Version 1.1.0 Desktop",
    about_desc="Built with Python, PySide6 (Qt 6), yt-dlp, Deno, mutagen, and FFmpeg — MP3, M4A, FLAC, OPUS, .lrc lyrics, cookies & auto theme.",
    lossless_note="FLAC keeps original lossless quality automatically (bitrate ignored)",
    playlist_title="Playlist Tracks",
    loading_playlist="Loading playlist tracks...",
    error_occurred="Something went wrong",
    clipboard_empty="Clipboard is empty",
    clipboard_detected="YouTube Music link detected in clipboard!",
    added_toast='Added "{title}" to download queue',
    added_playlist_toast="Added {count} tracks to download queue",
    skipped_duplicates_toast="Skipped {count} already-downloaded tracks",
    tracks_count="{count} tracks",
    download_selected="Download ({count})",
    tray_show="Open Chomrieng DL",
    tray_quit="Quit",
)


def get_strings(language: AppLanguage) -> AppStrings:
    return KHMER if language == AppLanguage.KHMER else ENGLISH
