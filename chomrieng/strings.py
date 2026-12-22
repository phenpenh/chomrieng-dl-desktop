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
    quick_tips_title: str
    quick_tip_1: str
    quick_tip_2: str
    quick_tip_3: str
    no_results: str
    download: str
    download_all: str
    select_all: str
    deselect_all: str
    audio_format: str
    audio_quality: str
    embed_cover_art: str
    embed_cover_art_desc: str
    crop_square: str
    crop_square_desc: str
    embed_metadata: str
    embed_metadata_desc: str
    start_download: str
    cancel: str
    retry: str
    remove: str
    delete: str
    open_folder: str
    reveal_file: str
    browse_folder: str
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
    settings_app: str
    settings_engine: str
    language_label: str
    theme_mode_label: str
    theme_auto: str
    theme_light: str
    theme_dark: str
    ffmpeg_ready: str
    ffmpeg_missing: str
    version_label: str
    about_desc: str
    lossless_note: str
    playlist_title: str
    loading_playlist: str
    error_occurred: str
    clipboard_empty: str
    added_toast: str
    added_playlist_toast: str
    tracks_count: str
    download_selected: str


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
    search_empty_subtitle="វាយឈ្មោះបទចម្រៀង អ្នកចម្រៀង ឬបិទភ្ជាប់ Link បទទោល ឬ Playlist ដើម្បីទាញយក។",
    quick_tips_title="គន្លឹះប្រើប្រាស់រហ័ស",
    quick_tip_1="ស្វែងរកលឿនផ្ទាល់ (~0.3 វិនាទី) ជាមួយ Suggestions",
    quick_tip_2="បិទភ្ជាប់ Link បទទោល ឬ Playlist / Album ទាំងមូល",
    quick_tip_3="ភ្ជាប់រូបគម្រប Album (1:1) និង Metadata ស្វ័យប្រវត្តិ",
    no_results="រកមិនឃើញលទ្ធផលទេ សូមសាកល្បងពាក្យផ្សេង។",
    download="ទាញយក",
    download_all="ទាញយកទាំងអស់",
    select_all="ជ្រើសទាំងអស់",
    deselect_all="ដកទាំងអស់",
    audio_format="ប្រភេទឯកសារ (Format)",
    audio_quality="គុណភាពសំឡេង (Bitrate)",
    embed_cover_art="ភ្ជាប់រូបគម្រប Album",
    embed_cover_art_desc="បញ្ចូលរូប Thumbnail ជា Album Cover ក្នុងឯកសារ",
    crop_square="កាត់រូបគម្របជាការ៉េ (1:1)",
    crop_square_desc="កាត់រូបវីដេអូ 16:9 ឱ្យទៅជាគម្រប Album ការ៉េស្អាត",
    embed_metadata="ភ្ជាប់ព័ត៌មានបទចម្រៀង (Metadata)",
    embed_metadata_desc="រក្សាទុកចំណងជើង អ្នកចម្រៀង Album និងឆ្នាំ",
    start_download="ចាប់ផ្តើមទាញយក",
    cancel="បោះបង់",
    retry="ព្យាយាមម្តងទៀត",
    remove="ដកចេញ",
    delete="លុប",
    open_folder="បើកថតឯកសារ",
    reveal_file="បង្ហាញឯកសារ",
    browse_folder="ជ្រើសថត",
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
    settings_defaults="ការកំណត់លំនាំដើម",
    settings_metadata="គម្រប Album និង Metadata",
    settings_app="ភាសា និងផ្ទៃកម្មវិធី",
    settings_engine="ម៉ាស៊ីនទាញយក (yt-dlp + FFmpeg)",
    language_label="ភាសាកម្មវិធី",
    theme_mode_label="ផ្ទៃកម្មវិធី (Background)",
    theme_auto="Auto (តាម Windows)",
    theme_light="ភ្លឺ (Light)",
    theme_dark="ងងឹត (Dark)",
    ffmpeg_ready="FFmpeg រួចរាល់",
    ffmpeg_missing="រកមិនឃើញ FFmpeg",
    version_label="ជំនាន់ 1.0.3 Desktop",
    about_desc="បង្កើតឡើងដោយ Python, PySide6 (Qt 6), yt-dlp និង FFmpeg សម្រាប់ទាញយកបទចម្រៀង និង Playlist ជា MP3, M4A, FLAC, OPUS។",
    lossless_note="FLAC រក្សាគុណភាពដើមដោយស្វ័យប្រវត្តិ (មិនកំណត់ Bitrate ទេ)",
    playlist_title="បទចម្រៀងក្នុង Playlist",
    loading_playlist="កំពុងទាញព័ត៌មាន Playlist...",
    error_occurred="មានបញ្ហាកើតឡើង",
    clipboard_empty="មិនមានអត្ថបទ ឬ Link ក្នុង Clipboard ទេ",
    added_toast='បានបន្ថែម "{title}" ទៅបញ្ជីទាញយក',
    added_playlist_toast="បានបន្ថែម {count} បទ ទៅបញ្ជីទាញយក",
    tracks_count="{count} បទ",
    download_selected="ទាញយក ({count} បទ)",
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
    search_empty_subtitle="Search by song title, artist, or paste any YouTube Music track or playlist URL.",
    quick_tips_title="Quick Tips",
    quick_tip_1="Instant YouTube Music search (~0.3s) with live suggestions",
    quick_tip_2="Paste a single track URL or full playlist / album URL",
    quick_tip_3="Embeds square (1:1) album art and metadata tags automatically",
    no_results="No results found. Try a different keyword.",
    download="Download",
    download_all="Download All",
    select_all="Select All",
    deselect_all="Deselect All",
    audio_format="Audio Format",
    audio_quality="Audio Quality (Bitrate)",
    embed_cover_art="Embed Album Cover Art",
    embed_cover_art_desc="Save track thumbnail as embedded album cover",
    crop_square="Crop Cover to Square (1:1)",
    crop_square_desc="Trim 16:9 thumbnails into crisp square album art",
    embed_metadata="Embed Metadata Tags",
    embed_metadata_desc="Write title, artist, album, and release year tags",
    start_download="Start Download",
    cancel="Cancel",
    retry="Retry",
    remove="Remove",
    delete="Delete",
    open_folder="Open Folder",
    reveal_file="Show in Folder",
    browse_folder="Browse",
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
    settings_defaults="Default Format",
    settings_metadata="Cover Art & Metadata",
    settings_app="Language & Appearance",
    settings_engine="Download Engine (yt-dlp + FFmpeg)",
    language_label="App Language",
    theme_mode_label="Appearance (Background)",
    theme_auto="Auto (System)",
    theme_light="Light",
    theme_dark="Dark",
    ffmpeg_ready="FFmpeg ready",
    ffmpeg_missing="FFmpeg not found",
    version_label="Version 1.0.3 Desktop",
    about_desc="Built with Python, PySide6 (Qt 6), yt-dlp, and FFmpeg for downloading songs and playlists in MP3, M4A, FLAC, and OPUS.",
    lossless_note="FLAC keeps original lossless quality automatically (bitrate ignored)",
    playlist_title="Playlist Tracks",
    loading_playlist="Loading playlist tracks...",
    error_occurred="Something went wrong",
    clipboard_empty="Clipboard is empty",
    added_toast='Added "{title}" to download queue',
    added_playlist_toast="Added {count} tracks to download queue",
    tracks_count="{count} tracks",
    download_selected="Download ({count})",
)


def get_strings(language: AppLanguage) -> AppStrings:
    return KHMER if language == AppLanguage.KHMER else ENGLISH
