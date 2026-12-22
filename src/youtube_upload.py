#!/usr/bin/env python3
"""Sube un video a YouTube como PRIVADO usando OAuth del dueño del canal.

Variables de entorno (nunca las pegues en chats ni las subas a git):
  YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET, YOUTUBE_REFRESH_TOKEN
  YOUTUBE_PRIVACY   private (defecto) | unlisted | public
  YOUTUBE_MADE_FOR_KIDS  true | false (defecto false; ajústalo a tu canal)

Cómo obtener el refresh token una sola vez: ver README.md, sección YouTube.
Ojo: con la pantalla de consentimiento OAuth en modo "Testing", el refresh
token caduca a los 7 días. Para que corra solo hay que publicar la app.
"""
from __future__ import annotations

import os
from pathlib import Path


def upload(video: Path, meta: dict) -> str:
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload

    missing = [k for k in ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET",
                           "YOUTUBE_REFRESH_TOKEN") if not os.environ.get(k)]
    if missing:
        raise SystemExit(f"Faltan variables: {', '.join(missing)} (ver README).")

    creds = Credentials(
        token=None,
        refresh_token=os.environ["YOUTUBE_REFRESH_TOKEN"],
        client_id=os.environ["YOUTUBE_CLIENT_ID"],
        client_secret=os.environ["YOUTUBE_CLIENT_SECRET"],
        token_uri="https://oauth2.googleapis.com/token",
        scopes=["https://www.googleapis.com/auth/youtube.upload"],
    )
    youtube = build("youtube", "v3", credentials=creds)
    body = {
        "snippet": {
            "title": meta["title"][:100],
            "description": meta.get("description", ""),
            "tags": meta.get("tags", []),
            "categoryId": "24",  # Entretenimiento
        },
        "status": {
            "privacyStatus": os.environ.get("YOUTUBE_PRIVACY", "private"),
            "selfDeclaredMadeForKids":
                os.environ.get("YOUTUBE_MADE_FOR_KIDS", "false") == "true",
            # Declara contenido sintético/IA cuando aplique.
            "containsSyntheticMedia": bool(meta.get("ai_generated", True)),
        },
    }
    request = youtube.videos().insert(
        part="snippet,status", body=body,
        media_body=MediaFileUpload(str(video), chunksize=-1, resumable=True))
    response = None
    while response is None:
        _, response = request.next_chunk()
    return response["id"]
