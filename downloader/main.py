import os
import glob
import tempfile
import subprocess
import msal
import requests
from fastapi import FastAPI, HTTPException, Header, BackgroundTasks
from pydantic import BaseModel

app = FastAPI()

API_SECRET = os.environ.get("API_SECRET")
CLIENT_ID = os.environ.get("MS_CLIENT_ID")
CLIENT_SECRET = os.environ.get("MS_CLIENT_SECRET")
TENANT_ID = os.environ.get("MS_TENANT_ID", "common")
REFRESH_TOKEN = os.environ.get("MS_REFRESH_TOKEN")
ONEDRIVE_FOLDER = os.environ.get("ONEDRIVE_FOLDER", "YouTubeDownloads")

class VideoRequest(BaseModel):
    url: str

def get_access_token():
    authority = "https://" + "https://microsoftonline.com" + TENANT_ID
    app_msal = msal.ConfidentialClientApplication(
        CLIENT_ID, authority=authority, client_credential=CLIENT_SECRET
    )
    result = app_msal.acquire_token_by_refresh_token(
        REFRESH_TOKEN, scopes=["Files.ReadWrite"]
    )
    if "access_token" not in result:
        raise Exception(f"Token refresh failed: {result.get('error_description')}")
    return result["access_token"]

def upload_to_onedrive(file_path: str, filename: str):
    token = get_access_token()
    headers = {"Authorization": f"Bearer {token}"}
    
    # Create an upload session (supports large video files up to 250GB)
    graph_base = "https://" + "https://microsoft.com"
    session_url = f"{graph_base}/me/drive/root:/{ONEDRIVE_FOLDER}/{filename}:/createUploadSession"
    session_res = requests.post(session_url, headers=headers)
    session_res.raise_for_status()
    upload_url = session_res.json()["uploadUrl"]

    file_size = os.path.getsize(file_path)
    chunk_size = 5 * 1024 * 1024  # 5 MB chunks

    with open(file_path, "rb") as f:
        start = 0
        while start < file_size:
            chunk = f.read(chunk_size)
            end = start + len(chunk) - 1
            chunk_headers = {
                "Content-Length": str(len(chunk)),
                "Content-Range": f"bytes {start}-{end}/{file_size}",
            }
            res = requests.put(upload_url, headers=chunk_headers, data=chunk)
            res.raise_for_status()
            start = end + 1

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
            
        video_path = files[0]
        filename = os.path.basename(video_path)
        upload_to_onedrive(video_path, filename)

@app.post("/download")
async def trigger_download(
    req: VideoRequest,
    background_tasks: BackgroundTasks,
    authorization: str = Header(None),
):
    if authorization != f"Bearer {API_SECRET}":
        raise HTTPException(status_code=401, detail="Unauthorized")
    
    # Run in background so Cloudflare Worker doesn't time out waiting for large downloads
    background_tasks.add_task(process_video, req.url)
    return {"status": "processing", "url": req.url}
