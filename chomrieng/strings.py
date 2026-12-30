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
    status_paused: str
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
    # v1.2.0 strings
    normalize_audio: str
    filename_template_label: str
    export_m3u8: str
    export_m3u8_btn: str
    m3u8_exported: str
    trim_title: str
    trim_start_label: str
    trim_end_label: str
    trim_btn: str
    trim_done: str
    speed_limit_label: str
    proxy_label: str
    custom_args_label: str
    settings_advanced: str
    import_batch: str
    batch_imported: str
    watched_playlists_title: str
    watch_playlist: str
    sync_playlist: str
    playlist_watched_toast: str
    retry_all_failed: str
    copy_log: str
    log_copied: str
    wifi_share_btn: str
    wifi_share_title: str
    wifi_share_desc: str
    wifi_start: str
    wifi_stop: str
    copy_url: str
    url_copied: str
    bulk_edit_btn: str
    bulk_edit_title: str
    bulk_edit_done: str
    karaoke_hint: str
    installer_ready: str
    # v2.0.0 KHUN Download Manager strings
    mode_audio: str
    mode_video: str
    mode_file: str
    video_format: str
    video_quality: str
    inspect_formats: str
    inspecting_formats: str
    subtitles_label: str
    subtitle_lang_label: str
    embed_subtitles: str
    pause_btn: str
    resume_btn: str
    cat_all: str
    cat_video: str
    cat_audio: str
    cat_document: str
    cat_archive: str
    cat_program: str
    video_folder_label: str
    downloads_folder_label: str
    direct_connections_label: str
    schedule_label: str
    post_action_label: str
    post_none: str
    post_sleep: str
    post_shutdown: str
    media_tools_btn: str
    media_tools_title: str
    tool_to_mp3: str
    tool_trim: str
    tool_compress: str
    tool_gif: str
    tool_done: str
    # v3.0.0 Phase 3-5 strings
    referer_label: str
    user_agent_label: str
    sponsorblock_label: str
    site_subfolder_label: str
    impersonate_label: str
    gallery_dl_label: str
    ytdlp_channel_label: str
    bridge_title: str
    bridge_enable_label: str
    bridge_token_label: str
    copy_token_btn: str
    token_copied: str
    open_ext_folder_btn: str
    refresh_link_btn: str
    refresh_link_title: str
    refresh_link_hint: str
    speed_graph_label: str
    # v4.0.0 Phase 6-7 strings
    bridge_ask_label: str
    ext_wizard_btn: str
    ext_wizard_title: str
    ext_wizard_body: str
    ext_test_btn: str
    update_ytdlp_btn: str
    updating_ytdlp: str
    ytdlp_updated_msg: str
    live_rec_btn: str
    live_rec_title: str
    live_rec_start: str
    live_rec_stop: str
    playlist_max_label: str
    playlist_date_label: str
    # v5.0.0 Phase 8-10 strings
    tab_browser: str
    browser_address_placeholder: str
    browser_new_tab: str
    browser_bookmark_toggle: str
    browser_ua_toggle: str
    browser_incognito: str
    browser_history_title: str
    browser_clear_history: str
    browser_open_url: str
    browser_detected_title: str
    browser_detected_hint: str
    browser_detected_btn: str
    browser_download_page: str
    browser_clear_media: str
    browser_no_media: str
    browser_unavailable: str
    adblock_title: str
    adblock_enable: str
    adblock_disable: str
    adblock_popup_shield: str
    adblock_whitelist_add: str
    adblock_whitelist_remove: str
    adblock_update_btn: str
    adblock_rules_count: str
    adblock_updated_msg: str
    site_rules_btn: str
    close: str
    download_now: str
    # v6.0.0 Phase 11-13 strings
    auto_update_title: str
    auto_check_updates_label: str
    auto_update_ytdlp_label: str
    auto_update_adblock_label: str
    auto_start_label: str
    auto_retry_label: str
    update_dialog_title: str
    update_now_btn: str
    remind_later_btn: str
    skip_version_btn: str
    update_sha_verified: str
    adblock_pause_5m: str
    adblock_resume: str
    adblock_custom_rules_btn: str
    rss_watcher_btn: str
    rss_watcher_title: str
    diagnostics_btn: str
    diagnostics_saved_msg: str
    # v7.0.0 Phase 14-16 strings
    bg_download_updates_label: str
    restart_to_update_banner: str
    restart_now_btn: str
    session_hint_open_browser: str
    bw_sched_label: str
    bw_day_limit_label: str
    font_scale_label: str
    scan_dups_btn: str
    enc_backup_export_btn: str
    enc_backup_import_btn: str
    shortcuts_btn: str
    # v8.0.0 UI Polish & Localization strings
    sidebar_update_btn: str
    update_all_btn: str
    update_all_started: str
    auto_retry_toast: str
    save_btn: str
    save_and_fetch_btn: str
    run_ffmpeg_btn: str
    custom_rules_hint: str
    rss_hint: str
    shortcuts_text: str
    dup_none_msg: str
    dup_found_msg: str
    enc_passphrase_prompt: str
    enc_passphrase_restore: str
    enc_saved_toast: str
    custom_rules_saved_toast: str
    rss_checking_toast: str
    downloading_update_toast: str
    file_not_found_toast: str
    ext_folder_missing_toast: str
    session_banner_msg: str
    default_mode_label: str


KHMER = AppStrings(
    app_title="KHUN Download Manager",
    app_subtitle="Universal Video, Music & File Downloader",
    tab_search="ស្វែងរក / Link",
    tab_queue="ទាញយក",
    tab_library="បណ្ណាល័យ",
    tab_settings="ការកំណត់",
    search_placeholder="ស្វែងរក ឬបិទភ្ជាប់ Link (YouTube, TikTok, Facebook, Instagram, File...)...",
    paste_link="បិទភ្ជាប់ Link",
    clear="សម្អាត",
    filter_songs="បទចម្រៀង",
    filter_playlists="Playlist / Album",
    search_button="ស្វែងរក",
    searching="កំពុងស្វែងរក...",
    search_empty_title="KHUN Download Manager",
    search_empty_subtitle="ទាញយកវីដេអូ 4K/1080p ចម្រៀង MP3/FLAC ឬ File ផ្ទាល់ពី 1,000+ Websites (YouTube, TikTok, Facebook, Instagram, X, Vimeo...)។",
    search_history_title="ការស្វែងរកថ្មីៗ",
    clear_history="សម្អាតប្រវត្តិ",
    quick_tips_title="គន្លឹះប្រើប្រាស់រហ័ស",
    quick_tip_1="បិទភ្ជាប់ Link ពីគ្រប់ Website — វីដេអូ, Playlist ឬ File (.zip, .pdf, .mp4)",
    quick_tip_2="បើក Clipboard Monitor ដើម្បីចាប់ Link ស្វ័យប្រវត្តិពេល Copy",
    quick_tip_3="ថតស្វ័យប្រវត្តិ៖ Videos/KHUN • Music/KHUN • Downloads/KHUN",
    no_results="រកមិនឃើញលទ្ធផលទេ សូមសាកល្បងពាក្យផ្សេង",
    download="ទាញយក",
    download_all="ទាញយកទាំងអស់",
    select_all="ជ្រើសទាំងអស់",
    deselect_all="ដកទាំងអស់",
    already_downloaded="✓ មានរួចហើយ",
    skip_duplicates="រំលងបទដែលមានរួចហើយ",
    audio_format="ប្រភេទសំឡេង (Audio)",
    audio_quality="គុណភាពសំឡេង (Bitrate)",
    meta_title_label="ចំណងជើង / ឈ្មោះ File",
    meta_artist_label="អ្នកចម្រៀង / ប្រភព",
    meta_album_label="Album / ចំណាំ",
    embed_cover_art="ភ្ជាប់រូបគម្រប Album",
    crop_square="កាត់រូបគម្របជាការ៉េ (1:1)",
    embed_metadata="ភ្ជាប់ Metadata",
    fetch_lyrics="ទាញយកអត្ថបទចម្រៀង (.lrc)",
    playlist_subfolder="បង្កើតថតរងសម្រាប់ Playlist",
    number_playlist_tracks="ដាក់លេខរៀងបទ (01 - ...)",
    clipboard_watch="ចាប់ Link ស្វ័យប្រវត្តិពី Clipboard",
    close_to_tray="បិទផ្ទាំងទៅ System Tray",
    cookies_title="Cookies (សម្រាប់ Facebook / Private Videos)",
    cookies_file_label="ឯកសារ cookies.txt",
    cookies_browser_label="ទាញ Cookies ពី Browser",
    cookies_none="មិនប្រើ",
    choose_file="ជ្រើស File...",
    clear_cookies="សម្អាត",
    start_download="ចាប់ផ្តើមទាញយក",
    cancel="បោះបង់",
    retry="ព្យាយាមម្តងទៀត",
    remove="ដកចេញ",
    delete="លុប",
    open_folder="បើកថត",
    reveal_file="បង្ហាញ File",
    browse_folder="ជ្រើស...",
    view_lyrics="អត្ថបទ",
    no_lyrics_found="រកមិនឃើញអត្ថបទចម្រៀងសម្រាប់បទនេះទេ។",
    library_search_placeholder="ស្វែងរកក្នុងបណ្ណាល័យ...",
    queue_empty_title="មិនទាន់មានការទាញយកទេ",
    queue_empty_subtitle="ស្វែងរក ឬបិទភ្ជាប់ Link វីដេអូ/ចម្រៀង/File ដើម្បីចាប់ផ្តើមទាញយក។",
    clear_completed="សម្អាតបញ្ចប់",
    status_queued="កំពុងរង់ចាំ...",
    status_downloading="កំពុងទាញយក",
    status_converting="កំពុងបម្លែង...",
    status_paused="បានផ្អាក",
    status_completed="បានបញ្ចប់",
    status_failed="បរាជ័យ",
    status_cancelled="បានបោះបង់",
    library_empty_title="បណ្ណាល័យទទេ",
    library_empty_subtitle="វីដេអូ ចម្រៀង និងឯកសារដែលទាញយករួច នឹងបង្ហាញនៅទីនេះ។",
    confirm_delete_title="លុបឯកសារ?",
    confirm_delete_body="តើអ្នកពិតជាចង់លុបឯកសារនេះចេញពីកុំព្យូទ័រមែនទេ?",
    save_folder_label="ថតចម្រៀង (Music)",
    concurrent_downloads_label="ចំនួនទាញយកក្នុងពេលតែមួយ",
    concurrent_downloads_unit="{n} items",
    settings_defaults="លំនាំដើម (Video / Audio / Folders)",
    settings_metadata="គម្រប Album, Metadata & Lyrics",
    settings_automation="Clipboard, Tray, Scheduler & Cookies",
    settings_app="ភាសា និងផ្ទៃកម្មវិធី (Theme)",
    settings_engine="ម៉ាស៊ីនទាញយក (yt-dlp + FFmpeg)",
    settings_backup="បម្រុងទុក និងស្តារទិន្នន័យ (Backup)",
    export_backup="នាំចេញ (.json)",
    import_backup="នាំចូល (.json)",
    backup_exported="បាននាំចេញ Backup រួចរាល់",
    backup_imported="បាននាំចូល {count} ធាតុ",
    check_updates="ពិនិត្យបច្ចុប្បន្នភាព",
    checking_updates="កំពុងពិនិត្យ...",
    up_to_date="អ្នកកំពុងប្រើជំនាន់ថ្មីបំផុតហើយ",
    update_available="មានជំនាន់ថ្មី {version}!",
    language_label="ភាសាកម្មវិធី",
    theme_mode_label="ផ្ទៃកម្មវិធី (Background)",
    theme_auto="Auto (តាម Windows)",
    theme_light="ភ្លឺ",
    theme_dark="ងងឹត",
    ffmpeg_ready="រួចរាល់",
    ffmpeg_missing="រកមិនឃើញ",
    deno_ready="រួចរាល់",
    deno_missing="រកមិនឃើញ",
    version_label="KHUN Download Manager v8.0.0",
    about_desc="Universal Video, Music & File Download Manager — Electric Blue–Purple Theme, 1,000+ yt-dlp sites, 4–8x HTTP Multi-Connection, Format Inspector, Subtitles, Cookies, Scheduler & FFmpeg Tools.",
    lossless_note="FLAC រក្សាគុណភាពដើមដោយស្វ័យប្រវត្តិ",
    playlist_title="បទក្នុង Playlist",
    loading_playlist="កំពុងវិភាគ Link ពី Website...",
    error_occurred="មានបញ្ហាកើតឡើង",
    clipboard_empty="មិនមាន Link ក្នុង Clipboard ទេ",
    clipboard_detected="រកឃើញ Link ថ្មី! តើចង់ទាញយកដោយ KHUN Download Manager ទេ?",
    added_toast="បានបន្ថែម \"{title}\" ទៅបញ្ជីទាញយក",
    added_playlist_toast="បានបន្ថែម {count} ធាតុ ទៅបញ្ជីទាញយក",
    skipped_duplicates_toast="បានរំលង {count} បទដែលមានរួចហើយ",
    tracks_count="{count} ធាតុ",
    download_selected="ទាញយក ({count})",
    tray_show="បង្ហាញ KHUN Download Manager",
    tray_quit="ចាកចេញ",
    normalize_audio="ធ្វើឱ្យសំឡេងស្មើគ្នា (loudnorm)",
    filename_template_label="ទម្រង់ឈ្មោះឯកសារ",
    export_m3u8="នាំចេញ .m3u8 ស្វ័យប្រវត្តិសម្រាប់ Playlist",
    export_m3u8_btn="នាំចេញ .m3u8",
    m3u8_exported="បាននាំចេញ .m3u8 រួចរាល់",
    trim_title="កាត់សំឡេង / Ringtone",
    trim_start_label="ចាប់ផ្តើម 0:15",
    trim_end_label="បញ្ចប់ 0:45",
    trim_btn="កាត់",
    trim_done="បានកាត់ឯកសាររួចរាល់",
    speed_limit_label="កំណត់ល្បឿន (ឧ. 2M, 500K)",
    proxy_label="Proxy URL",
    custom_args_label="Custom yt-dlp Flags",
    settings_advanced="ការកំណត់កម្រិតខ្ពស់",
    import_batch="នាំចូល .txt",
    batch_imported="បាននាំចូល {count} Link",
    watched_playlists_title="Playlist ដែលតាមដាន",
    watch_playlist="តាមដាន Playlist នេះ (Sync)",
    sync_playlist="Sync បទថ្មី",
    playlist_watched_toast="បានរក្សាទុក \"{title}\" ក្នុងបញ្ជីតាមដាន",
    retry_all_failed="Retry ទាំងអស់",
    copy_log="Copy Log",
    log_copied="បានចម្លង Error Log រួចរាល់",
    wifi_share_btn="Wi-Fi QR Share",
    wifi_share_title="ចែករំលែកតាម Wi-Fi (QR Code)",
    wifi_share_desc="ស្កេន QR Code លើទូរស័ព្ទ (ភ្ជាប់ Wi-Fi ដូចគ្នា) ដើម្បីទាញយកឯកសារ។",
    wifi_start="បើក Server",
    wifi_stop="បិទ Server",
    copy_url="Copy URL",
    url_copied="បានចម្លង URL រួចរាល់",
    bulk_edit_btn="កែ Tags រួម",
    bulk_edit_title="កែ Metadata រួមគ្នា",
    bulk_edit_done="បានកែ Tags ចំនួន {count} ធាតុ",
    karaoke_hint="ចុចលើបន្ទាត់ណាមួយ ដើម្បីលោតទៅនាទីនោះ",
    installer_ready="បានទាញយក Installer រួចរាល់ — កំពុងបើកដំឡើង...",
    mode_audio="សំឡេង (Audio)",
    mode_video="វីដេអូ (Video)",
    mode_file="File ផ្ទាល់",
    video_format="ប្រភេទវីដេអូ",
    video_quality="កម្រិតច្បាស់ (Resolution)",
    inspect_formats="ពិនិត្យ Resolution",
    inspecting_formats="កំពុងពិនិត្យ...",
    subtitles_label="ទាញយក Subtitle (.srt)",
    subtitle_lang_label="ភាសា Subtitle",
    embed_subtitles="បញ្ចូល Subtitle ក្នុងវីដេអូ",
    pause_btn="ផ្អាក",
    resume_btn="បន្ត",
    cat_all="ទាំងអស់",
    cat_video="វីដេអូ",
    cat_audio="ចម្រៀង",
    cat_document="ឯកសារ",
    cat_archive="ZIP/RAR",
    cat_program="កម្មវិធី",
    video_folder_label="ថតវីដេអូ (Videos)",
    downloads_folder_label="ថតឯកសារ (Downloads)",
    direct_connections_label="Direct HTTP Threads (1–8)",
    schedule_label="ម៉ោងចាប់ផ្តើម (HH:MM)",
    post_action_label="ពេលទាញយកចប់",
    post_none="គ្មាន",
    post_sleep="Sleep កុំព្យូទ័រ",
    post_shutdown="Shutdown កុំព្យូទ័រ",
    media_tools_btn="FFmpeg Tools",
    media_tools_title="ឧបករណ៍ FFmpeg (Convert / Trim / Compress / GIF)",
    tool_to_mp3="Video → MP3 (320k)",
    tool_trim="កាត់ Start–End",
    tool_compress="បង្រួម 720p MP4",
    tool_gif="បង្កើត GIF",
    tool_done="ដំណើរការ FFmpeg រួចរាល់",
    referer_label="Referer URL (ជំនួយកុំឲ្យ 403)",
    user_agent_label="User-Agent (ជម្រើស)",
    sponsorblock_label="SponsorBlock — កាត់ពាណិជ្ជកម្ម YouTube ស្វ័យប្រវត្តិ",
    site_subfolder_label="បំបែកថតរងតាមវេបសាយ (Videos/KHUN/TikTok, YouTube...)",
    impersonate_label="TLS Impersonation (curl_cffi — បន្លំ Chrome)",
    gallery_dl_label="ប្រើ gallery-dl ជំនួយពេល yt-dlp រកមិនឃើញ",
    ytdlp_channel_label="Channel អាប់ដេត yt-dlp",
    bridge_title="KHUN Browser Extension Bridge (127.0.0.1)",
    bridge_enable_label="បើក Localhost Bridge សម្រាប់ Chrome/Edge/Firefox Extension",
    bridge_token_label="Bridge Token",
    copy_token_btn="Copy Token",
    token_copied="បានចម្លង Bridge Token",
    open_ext_folder_btn="បើកថត Extension",
    refresh_link_btn="Refresh Link",
    refresh_link_title="ប្ដូរ Link ថ្មី (រក្សាភាគរយទាញយក)",
    refresh_link_hint="បិទភ្ជាប់ Link ថ្មីដែលមិនទាន់ផុតកំណត់៖",
    speed_graph_label="ល្បឿនទាញយកផ្ទាល់",
    bridge_ask_label="សួរជម្រើស Quality មុនទាញយកពី Browser Extension (ដូច IDM)",
    ext_wizard_btn="Extension Setup Wizard",
    ext_wizard_title="ដំឡើង KHUN Browser Extension",
    ext_wizard_body="១. បើក chrome://extensions ឬ edge://extensions\n២. បើក Developer mode\n៣. ចុច Load unpacked រួចជ្រើសថត browser_extension\n\n* Native Messaging Auto-Pair ត្រូវបានចុះឈ្មោះក្នុង Setup.exe ដោយស្វ័យប្រវត្តិ (មិនបាច់ Copy Token ទេ!)",
    ext_test_btn="សាកល្បងតភ្ជាប់ Bridge",
    update_ytdlp_btn="អាប់ដេត yt-dlp.exe (Stable/Nightly)",
    updating_ytdlp="កំពុងអាប់ដេត yt-dlp...",
    ytdlp_updated_msg="បានអាប់ដេត yt-dlp ទៅ {ver}",
    live_rec_btn="ថត Live Stream",
    live_rec_title="ថតវីដេអូ Live Stream (.m3u8 / YouTube Live / Twitch)",
    live_rec_start="ចាប់ផ្តើមថត",
    live_rec_stop="បញ្ឈប់ & រក្សាទុក",
    playlist_max_label="ចំនួនវីដេអូអតិបរមាក្នុង Channel/Playlist (0=ទាំងអស់)",
    playlist_date_label="ទាញយកតែក្រោយថ្ងៃ (YYYY-MM-DD)",
    tab_browser="Browser",
    browser_address_placeholder="វាយអាសយដ្ឋាន website ឬស្វែងរក Google...",
    browser_new_tab="Tab ថ្មី",
    browser_bookmark_toggle="រក្សាទុក Bookmark",
    browser_ua_toggle="ប្ដូរ Desktop / Mobile UA",
    browser_incognito="Incognito Mode",
    browser_history_title="ប្រវត្តិ Browser",
    browser_clear_history="សម្អាតប្រវត្តិ",
    browser_open_url="បើក Link",
    browser_detected_title="វីដេអូ / Media ដែលរកឃើញ",
    browser_detected_hint="ជ្រើសវីដេអូ ឬ stream (.m3u8/.mpd/.mp4) ដើម្បីទាញយកជាមួយ Headers/Cookies៖",
    browser_detected_btn="ទាញយក ({count})",
    browser_download_page="ទាញយកទំព័រនេះ",
    browser_clear_media="សម្អាត",
    browser_no_media="កំពុងស្វែងរកវីដេអូ... ចុច Play វីដេអូនៅលើ website",
    browser_unavailable="PySide6-WebEngine មិនមាននៅលើប្រព័ន្ធនេះទេ។",
    adblock_title="Pro Ads Blocker & Popup Shield",
    adblock_enable="បើក Ads Blocker",
    adblock_disable="បិទ Ads Blocker",
    adblock_popup_shield="ទប់ស្កាត់ Popup & Redirect Ads",
    adblock_whitelist_add="លើកលែង website នេះ (Whitelist)",
    adblock_whitelist_remove="ដកចេញពី Whitelist",
    adblock_update_btn="អាប់ដេត Filter Lists (EasyList)",
    adblock_rules_count="Rules: {domains} domains • {css} CSS",
    adblock_updated_msg="បានអាប់ដេត AdBlock rules: +{count}",
    site_rules_btn="កែ Custom Site Rules (JSON)",
    close="បិទ",
    download_now="ទាញយកឥឡូវ",
    auto_update_title="Auto-Update & ស្វ័យប្រវត្តិកម្ម",
    auto_check_updates_label="ពិនិត្យ Update កម្មវិធីស្វ័យប្រវត្តិពេលបើក (1 ដង/ថ្ងៃ)",
    auto_update_ytdlp_label="Auto-update sidecar yt-dlp.exe ពេលបើក",
    auto_update_adblock_label="Auto-update AdBlock Filter Lists ពេលបើក",
    auto_start_label="បើកកម្មវិធីស្វ័យប្រវត្តិពេលចូល Windows",
    auto_retry_label="ចំនួនដង Retry ស្វ័យប្រវត្តិពេលដាច់អ៊ីនធឺណិត (0-5)",
    update_dialog_title="មាន KHUN Download Manager ជំនាន់ថ្មី!",
    update_now_btn="ទាញយក & ដំឡើងឥឡូវ",
    remind_later_btn="រំលឹកពេលក្រោយ",
    skip_version_btn="រំលងជំនាន់នេះ",
    update_sha_verified="SHA-256 ផ្ទៀងផ្ទាត់រួច",
    adblock_pause_5m="ផ្អាក AdBlock 5 នាទី",
    adblock_resume="បើក AdBlock វិញ",
    adblock_custom_rules_btn="កែ Custom AdBlock Rules",
    rss_watcher_btn="RSS / YouTube Channel Watcher",
    rss_watcher_title="តាមដាន Channel / RSS Feeds",
    diagnostics_btn="នាំចេញ Diagnostics (.zip)",
    diagnostics_saved_msg="បានរក្សាទុក Diagnostics៖ {path}",
    bg_download_updates_label="ទាញយក Update ស្ងាត់ៗទុកជាមុន (Restart to Update)",
    restart_to_update_banner="Update v{ver} រួចរាល់ — Restart ដើម្បីដំឡើង!",
    restart_now_btn="Restart & ដំឡើង",
    session_hint_open_browser="បើកក្នុង Tab Browser (ដើម្បីផ្ទៀងផ្ទាត់ / Login)",
    bw_sched_label="Smart Bandwidth Scheduler (កំណត់ល្បឿនថ្ងៃ / ពេញពេលយប់)",
    bw_day_limit_label="ល្បឿនថ្ងៃ (ឧ. 2M, 500K)",
    font_scale_label="ទំហំអក្សរ UI (Khmer Font Scale)",
    scan_dups_btn="ស្កេនឯកសារស្ទួន (SHA-256)",
    enc_backup_export_btn="Encrypted Backup (.khunbak)",
    enc_backup_import_btn="Restore Encrypted (.khunbak)",
    shortcuts_btn="បញ្ជី Keyboard Shortcuts",
    sidebar_update_btn="⟳ ពិនិត្យ Update (v{ver})",
    update_all_btn="Update ទាំងអស់",
    update_all_started="កំពុងពិនិត្យ & អាប់ដេត App + yt-dlp + AdBlock...",
    auto_retry_toast="កំពុងសាកល្បងឡើងវិញស្វ័យប្រវត្តិ ({attempt}/{max})៖ {title}",
    save_btn="រក្សាទុក",
    save_and_fetch_btn="រក្សាទុក & ទាញយកថ្មី",
    run_ffmpeg_btn="ដំណើរការ FFmpeg",
    custom_rules_hint="មួយ Rule ក្នុងមួយបន្ទាត់៖ ||ads.example.com^   @@||safe.example.com^   site.com##.banner",
    rss_hint="មួយ RSS/Atom URL ក្នុងមួយបន្ទាត់ (ឧ. https://www.youtube.com/feeds/videos.xml?channel_id=UC...):",
    shortcuts_text=(
        "Ctrl + V / បិទភ្ជាប់ Link       ស្វែងរក/ទាញយក Link ភ្លាមៗ\n"
        "Media Play / Pause              ចាក់/ផ្អាកតន្ត្រីក្នុងកម្មវិធី\n"
        "Media Next / Prev               ប្ដូរបទបន្ទាប់/មុន\n"
        "Drag & Drop URL                 ទម្លាក់ Link ដើម្បីទាញយក\n"
        "Double-click Tray icon          បង្ហាញផ្ទាំង KHUN DM វិញ\n"
        "Enter ក្នុង Address bar         បើក website ឬស្វែងរក Google"
    ),
    dup_none_msg="រកមិនឃើញឯកសារស្ទួនទេ (SHA-256)។",
    dup_found_msg="រកឃើញឯកសារស្ទួន {groups} ក្រុម — អាចសន្សំទំហំ ~{mb:.1f} MB:\n",
    enc_passphrase_prompt="បញ្ចូលពាក្យសម្ងាត់ Backup (យ៉ាងតិច 4 តួអក្សរ)៖",
    enc_passphrase_restore="បញ្ចូលពាក្យសម្ងាត់ Backup៖",
    enc_saved_toast="បានរក្សាទុក Encrypted Backup៖ {name}",
    custom_rules_saved_toast="បានរក្សាទុក Custom AdBlock rules (+{count})",
    rss_checking_toast="កំពុងពិនិត្យ RSS feed ចំនួន {count}...",
    downloading_update_toast="កំពុងទាញយក v{ver}...",
    file_not_found_toast="រកមិនឃើញឯកសារនៅលើកុំព្យូទ័រទេ។",
    ext_folder_missing_toast="រកមិនឃើញថត Browser Extension ទេ។",
    session_banner_msg="Website នេះទាមទារការផ្ទៀងផ្ទាត់ ឬ Login៖",
    default_mode_label="ទម្រង់ទាញយកលំនាំដើម",
)


ENGLISH = AppStrings(
    app_title="KHUN Download Manager",
    app_subtitle="Universal Video, Music & File Downloader",
    tab_search="Search / Link",
    tab_queue="Queue",
    tab_library="Library",
    tab_settings="Settings",
    search_placeholder="Search or paste any URL (YouTube, TikTok, Facebook, Instagram, File...)...",
    paste_link="Paste Link",
    clear="Clear",
    filter_songs="Songs",
    filter_playlists="Playlists / Albums",
    search_button="Search",
    searching="Searching...",
    search_empty_title="KHUN Download Manager",
    search_empty_subtitle="Download 4K/1080p videos, MP3/FLAC music, or direct files from 1,000+ websites (YouTube, TikTok, Facebook, Instagram, X, Vimeo...).",
    search_history_title="Recent Searches",
    clear_history="Clear History",
    quick_tips_title="Quick Tips",
    quick_tip_1="Paste any URL — video, playlist, or direct file (.zip, .pdf, .mp4)",
    quick_tip_2="Enable Clipboard Monitor to auto-detect copied links",
    quick_tip_3="Smart folders: Videos/KHUN • Music/KHUN • Downloads/KHUN",
    no_results="No results found. Try a different keyword.",
    download="Download",
    download_all="Download All",
    select_all="Select All",
    deselect_all="Deselect All",
    already_downloaded="✓ Downloaded",
    skip_duplicates="Skip already downloaded",
    audio_format="Audio Format",
    audio_quality="Audio Quality (Bitrate)",
    meta_title_label="Title / Filename",
    meta_artist_label="Artist / Source",
    meta_album_label="Album / Note",
    embed_cover_art="Embed Album Cover Art",
    crop_square="Crop Cover to Square (1:1)",
    embed_metadata="Embed Metadata Tags",
    fetch_lyrics="Fetch Synced Lyrics (.lrc)",
    playlist_subfolder="Create playlist subfolder",
    number_playlist_tracks="Number playlist tracks (01 - ...)",
    clipboard_watch="Auto-detect links from Clipboard",
    close_to_tray="Minimize to System Tray on close",
    cookies_title="Cookies (Facebook / Private Videos)",
    cookies_file_label="cookies.txt file",
    cookies_browser_label="Browser cookies",
    cookies_none="None",
    choose_file="Choose File...",
    clear_cookies="Clear",
    start_download="Start Download",
    cancel="Cancel",
    retry="Retry",
    remove="Remove",
    delete="Delete",
    open_folder="Open Folder",
    reveal_file="Reveal File",
    browse_folder="Browse...",
    view_lyrics="Lyrics",
    no_lyrics_found="No lyrics found for this track.",
    library_search_placeholder="Filter library...",
    queue_empty_title="Download queue is empty",
    queue_empty_subtitle="Search or paste any video, music, or file URL to begin.",
    clear_completed="Clear Completed",
    status_queued="Queued...",
    status_downloading="Downloading",
    status_converting="Converting...",
    status_paused="Paused",
    status_completed="Completed",
    status_failed="Failed",
    status_cancelled="Cancelled",
    library_empty_title="Library is empty",
    library_empty_subtitle="Your downloaded videos, music, and files appear here.",
    confirm_delete_title="Delete file?",
    confirm_delete_body="Remove this file from your computer?",
    save_folder_label="Music Folder",
    concurrent_downloads_label="Simultaneous downloads",
    concurrent_downloads_unit="{n} items",
    settings_defaults="Defaults (Video / Audio / Folders)",
    settings_metadata="Cover Art, Metadata & Lyrics",
    settings_automation="Clipboard, Tray, Scheduler & Cookies",
    settings_app="Language & Appearance",
    settings_engine="Engine (yt-dlp + FFmpeg)",
    settings_backup="Backup & Restore",
    export_backup="Export (.json)",
    import_backup="Import (.json)",
    backup_exported="Backup exported successfully",
    backup_imported="Imported {count} item(s)",
    check_updates="Check Updates",
    checking_updates="Checking...",
    up_to_date="You are on the latest version",
    update_available="Update available: {version}",
    language_label="App Language",
    theme_mode_label="Appearance (Background)",
    theme_auto="Auto (System)",
    theme_light="Light",
    theme_dark="Dark",
    ffmpeg_ready="Ready",
    ffmpeg_missing="Not found",
    deno_ready="Ready",
    deno_missing="Not found",
    version_label="KHUN Download Manager v8.0.0",
    about_desc="Universal Video, Music & File Download Manager — Electric Blue–Purple Theme, 1,000+ yt-dlp sites, 4–8x HTTP Multi-Connection, Format Inspector, Subtitles, Cookies, Scheduler & FFmpeg Tools.",
    lossless_note="FLAC keeps original lossless quality automatically",
    playlist_title="Playlist Items",
    loading_playlist="Analyzing website URL...",
    error_occurred="Something went wrong",
    clipboard_empty="Clipboard does not contain a URL",
    clipboard_detected="Link detected! Download with KHUN Download Manager?",
    added_toast="Added \"{title}\" to queue",
    added_playlist_toast="Added {count} item(s) to queue",
    skipped_duplicates_toast="Skipped {count} already downloaded item(s)",
    tracks_count="{count} items",
    download_selected="Download ({count})",
    tray_show="Show KHUN Download Manager",
    tray_quit="Quit",
    normalize_audio="Normalize loudness (loudnorm)",
    filename_template_label="Filename template",
    export_m3u8="Auto-export .m3u8 for playlists",
    export_m3u8_btn="Export .m3u8",
    m3u8_exported="Exported .m3u8 playlist",
    trim_title="Trim / Ringtone Cut",
    trim_start_label="Start 0:15",
    trim_end_label="End 0:45",
    trim_btn="Trim",
    trim_done="Trimmed copy saved",
    speed_limit_label="Speed limit (e.g. 2M, 500K)",
    proxy_label="Proxy URL",
    custom_args_label="Custom yt-dlp Flags",
    settings_advanced="Advanced Settings",
    import_batch="Import .txt",
    batch_imported="Imported {count} link(s)",
    watched_playlists_title="Watched Playlists",
    watch_playlist="Save to Watch List (Sync)",
    sync_playlist="Sync New",
    playlist_watched_toast="Saved \"{title}\" to Watch List",
    retry_all_failed="Retry All Failed",
    copy_log="Copy Log",
    log_copied="Error log copied to clipboard",
    wifi_share_btn="Wi-Fi QR Share",
    wifi_share_title="Wi-Fi QR Share",
    wifi_share_desc="Scan this QR code from your phone on the same Wi-Fi to download files.",
    wifi_start="Start Server",
    wifi_stop="Stop Server",
    copy_url="Copy URL",
    url_copied="URL copied to clipboard",
    bulk_edit_btn="Bulk Tags",
    bulk_edit_title="Bulk Edit Metadata",
    bulk_edit_done="Updated tags for {count} item(s)",
    karaoke_hint="Click any synced line to seek playback",
    installer_ready="Installer downloaded — launching setup...",
    mode_audio="Audio",
    mode_video="Video",
    mode_file="Direct File",
    video_format="Video Format",
    video_quality="Resolution",
    inspect_formats="Inspect Resolutions",
    inspecting_formats="Inspecting...",
    subtitles_label="Download Subtitles (.srt)",
    subtitle_lang_label="Subtitle Lang",
    embed_subtitles="Embed Subtitles into Video",
    pause_btn="Pause",
    resume_btn="Resume",
    cat_all="All",
    cat_video="Videos",
    cat_audio="Music",
    cat_document="Documents",
    cat_archive="Archives",
    cat_program="Programs",
    video_folder_label="Videos Folder",
    downloads_folder_label="Downloads Folder",
    direct_connections_label="Direct HTTP Threads (1–8)",
    schedule_label="Schedule start time (HH:MM)",
    post_action_label="When queue finishes",
    post_none="Do nothing",
    post_sleep="Sleep PC",
    post_shutdown="Shutdown PC",
    media_tools_btn="FFmpeg Tools",
    media_tools_title="FFmpeg Tools (Convert / Trim / Compress / GIF)",
    tool_to_mp3="Video → MP3 (320k)",
    tool_trim="Trim Start–End",
    tool_compress="Compress 720p MP4",
    tool_gif="Export GIF",
    tool_done="FFmpeg task completed",
    referer_label="Referer URL (anti-403)",
    user_agent_label="User-Agent (optional)",
    sponsorblock_label="SponsorBlock — Auto-skip YouTube sponsors",
    site_subfolder_label="Auto-sort Videos by Website (Videos/KHUN/TikTok, YouTube...)",
    impersonate_label="TLS Impersonation (curl_cffi — Chrome fingerprint)",
    gallery_dl_label="Fallback to gallery-dl when yt-dlp fails",
    ytdlp_channel_label="yt-dlp Update Channel",
    bridge_title="KHUN Browser Extension Bridge (127.0.0.1)",
    bridge_enable_label="Enable Localhost Bridge for Chrome/Edge/Firefox Extension",
    bridge_token_label="Bridge Token",
    copy_token_btn="Copy Token",
    token_copied="Bridge token copied to clipboard",
    open_ext_folder_btn="Open Extension Folder",
    refresh_link_btn="Refresh Link",
    refresh_link_title="Refresh Expired Link (Keep Resume Progress)",
    refresh_link_hint="Paste a fresh non-expired download URL below:",
    speed_graph_label="Live Speed",
    bridge_ask_label="Ask quality before starting downloads from Browser Extension (IDM-style)",
    ext_wizard_btn="Extension Setup Wizard",
    ext_wizard_title="KHUN Browser Extension Setup",
    ext_wizard_body="1. Open chrome://extensions or edge://extensions\n2. Enable Developer mode\n3. Click Load unpacked and select the browser_extension folder\n\n* Native Messaging Auto-Pair is registered automatically by Setup.exe (no manual Token copy needed!)",
    ext_test_btn="Test Bridge Connection",
    update_ytdlp_btn="Update yt-dlp.exe (Stable/Nightly)",
    updating_ytdlp="Updating yt-dlp...",
    ytdlp_updated_msg="Updated yt-dlp to {ver}",
    live_rec_btn="Record Live Stream",
    live_rec_title="Live Stream Recorder (.m3u8 / YouTube Live / Twitch)",
    live_rec_start="Start Recording",
    live_rec_stop="Stop & Save MP4",
    playlist_max_label="Max Channel/Playlist videos (0 = all)",
    playlist_date_label="Only after date (YYYY-MM-DD)",
    tab_browser="Browser",
    browser_address_placeholder="Enter website URL or search Google...",
    browser_new_tab="New Tab",
    browser_bookmark_toggle="Toggle Bookmark",
    browser_ua_toggle="Switch Desktop / Mobile UA",
    browser_incognito="Incognito Mode",
    browser_history_title="Browser History",
    browser_clear_history="Clear History",
    browser_open_url="Open URL",
    browser_detected_title="Detected Video / Media Streams",
    browser_detected_hint="Choose a video or stream (.m3u8/.mpd/.mp4) to download with captured Headers/Cookies:",
    browser_detected_btn="Download ({count})",
    browser_download_page="Download This Page",
    browser_clear_media="Clear",
    browser_no_media="Sniffing videos... Press Play on any video page",
    browser_unavailable="PySide6-WebEngine is not installed on this system.",
    adblock_title="Pro Ads Blocker & Popup Shield",
    adblock_enable="Enable Ads Blocker",
    adblock_disable="Disable Ads Blocker",
    adblock_popup_shield="Block Popup & Redirect Ads",
    adblock_whitelist_add="Whitelist this site",
    adblock_whitelist_remove="Remove site from Whitelist",
    adblock_update_btn="Update Filter Lists (EasyList)",
    adblock_rules_count="Rules: {domains} domains • {css} CSS",
    adblock_updated_msg="AdBlock rules updated: +{count}",
    site_rules_btn="Edit Custom Site Rules (JSON)",
    close="Close",
    download_now="Download Now",
    auto_update_title="Auto-Update & Automation",
    auto_check_updates_label="Auto-check app updates on launch (daily)",
    auto_update_ytdlp_label="Auto-update sidecar yt-dlp.exe on launch",
    auto_update_adblock_label="Auto-update AdBlock filter lists on launch",
    auto_start_label="Launch automatically when Windows starts",
    auto_retry_label="Auto-retry count on network drop (0–5)",
    update_dialog_title="New KHUN Download Manager Available!",
    update_now_btn="Download & Install Now",
    remind_later_btn="Remind Later",
    skip_version_btn="Skip This Version",
    update_sha_verified="SHA-256 Verified",
    adblock_pause_5m="Pause AdBlock (5 min)",
    adblock_resume="Resume AdBlock",
    adblock_custom_rules_btn="Edit Custom AdBlock Rules",
    rss_watcher_btn="RSS / YouTube Channel Watcher",
    rss_watcher_title="Watched Channels / RSS Feeds",
    diagnostics_btn="Export Diagnostics (.zip)",
    diagnostics_saved_msg="Saved diagnostics report: {path}",
    bg_download_updates_label="Pre-download updates silently in background (Restart to Update)",
    restart_to_update_banner="Update v{ver} is ready — Restart to install!",
    restart_now_btn="Restart & Install",
    session_hint_open_browser="Open in In-App Browser (to verify / sign in)",
    bw_sched_label="Smart Bandwidth Scheduler (day throttle / full speed overnight)",
    bw_day_limit_label="Daytime limit (e.g. 2M, 500K)",
    font_scale_label="UI Font Scale (Khmer Readability)",
    scan_dups_btn="Scan Duplicates (SHA-256)",
    enc_backup_export_btn="Encrypted Backup (.khunbak)",
    enc_backup_import_btn="Restore Encrypted (.khunbak)",
    shortcuts_btn="Keyboard Shortcuts",
    sidebar_update_btn="⟳ Check Update (v{ver})",
    update_all_btn="Update All",
    update_all_started="Checking & updating App + yt-dlp + AdBlock...",
    auto_retry_toast="Auto-retrying ({attempt}/{max}): {title}",
    save_btn="Save",
    save_and_fetch_btn="Save & Fetch Latest",
    run_ffmpeg_btn="Run FFmpeg",
    custom_rules_hint="One rule per line: ||ads.example.com^   @@||safe.example.com^   site.com##.banner",
    rss_hint="One RSS/Atom URL per line (e.g. https://www.youtube.com/feeds/videos.xml?channel_id=UC...):",
    shortcuts_text=(
        "Ctrl + V / Paste Link       Resolve URL or playlist immediately\n"
        "Media Play / Pause          Play / Pause built-in audio player\n"
        "Media Next / Prev           Skip to next / previous library track\n"
        "Drag & Drop URL             Queue dropped website links\n"
        "Double-click tray icon      Restore KHUN Download Manager\n"
        "Enter in Browser bar        Navigate URL or search Google"
    ),
    dup_none_msg="No duplicate files found (SHA-256).",
    dup_found_msg="Found {groups} duplicate group(s) — ~{mb:.1f} MB reclaimable:\n",
    enc_passphrase_prompt="Enter backup passphrase (min 4 chars):",
    enc_passphrase_restore="Enter backup passphrase:",
    enc_saved_toast="Saved encrypted backup: {name}",
    custom_rules_saved_toast="Saved custom AdBlock rules (+{count})",
    rss_checking_toast="Checking {count} RSS feed(s)...",
    downloading_update_toast="Downloading v{ver}...",
    file_not_found_toast="File not found on disk.",
    ext_folder_missing_toast="Extension folder not found.",
    session_banner_msg="This site needs verification or login:",
    default_mode_label="Default Mode",
)


def get_strings(lang: AppLanguage) -> AppStrings:
    return KHMER if lang == AppLanguage.KHMER else ENGLISH
