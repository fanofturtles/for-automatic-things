import os
import glob
import tempfile
import subprocess
from fastapi import FastAPI, HTTPException, Header, BackgroundTasks
from pydantic import BaseModel

app = FastAPI()

API_SECRET = os.environ.get("API_SECRET")
RCLONE_TOKEN = os.environ.get("RCLONE_TOKEN")
ONEDRIVE_FOLDER = os.environ.get("ONEDRIVE_FOLDER", "YouTubeDownloads")

class VideoRequest(BaseModel):
    url: str

@app.get("/auth")
def start_rclone_auth():
    # Runs rclone authorize in the background and prints the login URL + token to Railway's Deploy Logs
    subprocess.Popen(["rclone", "authorize", "onedrive", "--auth-no-open-browser"])
    return {"status": "Check your Railway Deploy Logs now for the Microsoft login link!"}

def upload_to_onedrive(file_path: str):
    env = os.environ.copy()
    env["RCLONE_CONFIG_ONEDRIVE_TYPE"] = "onedrive"
    env["RCLONE_CONFIG_ONEDRIVE_TOKEN"] = RCLONE_TOKEN
    env["RCLONE_CONFIG_ONEDRIVE_DRIVE_TYPE"] = "personal"

    cmd = ["rclone", "copy", file_path, f"onedrive:{ONEDRIVE_FOLDER}"]
    subprocess.run(cmd, env=env, check=True)

def process_video(url: str):
    with tempfile.TemporaryDirectory() as tmpdir:
        output_template = os.path.join(tmpdir, "%(title)s.%(ext)s")
        cmd = [
            "yt-dlp",
            "-f", "bv*+ba/b",
            "--merge-output-format", "mp4",
            "-o", output_template,
            url,
        ]
        subprocess.run(cmd, check=True)

        files = glob.glob(os.path.join(tmpdir, "*.mp4"))
        if not files:
            raise Exception("Download finished, but no MP4 file was found.")

        upload_to_onedrive(files[0])

@app.post("/download")
async def trigger_download(
    req: VideoRequest,
    background_tasks: BackgroundTasks,
    authorization: str = Header(None),
):
    if authorization != f"Bearer {API_SECRET}":
        raise HTTPException(status_code=401, detail="Unauthorized")

    background_tasks.add_task(process_video, req.url)
    return {"status": "processing", "url": req.url}
