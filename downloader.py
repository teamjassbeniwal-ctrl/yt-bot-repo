import yt_dlp, zipfile, os, shutil
from pathlib import Path

DOWNLOAD_DIR = Path("/tmp/ytbot"); DOWNLOAD_DIR.mkdir(exist_ok=True)

YDL_OPTS = {
    "outtmpl": str(DOWNLOAD_DIR / "%(playlist_title)s/%(playlist_index)03d - %(title)s.%(ext)s"),
    "format": "best[ext=mp4]/best",
    "quiet": True, "no_warnings": True,
    "noplaylist": False,
    "remote_components": ["ejs:github"],
    "extractor_args": {"youtubepot-bgutilhttp": {"base_url": ["http://127.0.0.1:4416"]}},
}

def download_single(url: str, audio: bool = False) -> str:
    opts = YDL_OPTS.copy()
    opts["noplaylist"] = True
    if audio:
        opts["format"] = "bestaudio/best"
        opts["postprocessors"] = [{"key": "FFmpegExtractAudio",
                                    "preferredcodec": "mp3", "preferredquality": "192"}]
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
        f = ydl.prepare_filename(info)
        return str(Path(f).with_suffix(".mp3")) if audio else f

def download_playlist_zip(url: str, audio: bool = False) -> str:
    """Playlist download → ZIP, returns zip path"""
    opts = YDL_OPTS.copy()
    if audio:
        opts["format"] = "bestaudio/best"
        opts["postprocessors"] = [{"key": "FFmpegExtractAudio",
                                    "preferredcodec": "mp3", "preferredquality": "192"}]
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
        playlist_dir = DOWNLOAD_DIR / (info.get("title") or "playlist")
    zip_path = str(playlist_dir) + ".zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for root, _, files in os.walk(playlist_dir):
            for f in files:
                fp = os.path.join(root, f)
                zf.write(fp, os.path.relpath(fp, playlist_dir))
    shutil.rmtree(playlist_dir, ignore_errors=True)
    return zip_path
