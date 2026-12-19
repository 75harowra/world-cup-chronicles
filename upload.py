"""Publish an explicitly chosen, previously generated artifact to this channel only."""
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from production import OUT, ROOT, next_episode, verify, write


def required(name):
    value=os.environ.get(name,'').strip()
    if not value: raise RuntimeError(f'Missing {name} for the NEW channel')
    return value


def main():
    target=required('YOUTUBE_CHANNEL_ID')
    if not target.startswith('UC') or len(target)!=24:
        raise RuntimeError('Set the exact new YouTube channel ID (UC...)')
    credentials=Credentials(token=None,refresh_token=required('YOUTUBE_REFRESH_TOKEN'),token_uri='https://oauth2.googleapis.com/token',client_id=required('YOUTUBE_CLIENT_ID'),client_secret=required('YOUTUBE_CLIENT_SECRET'))
    credentials.refresh(Request())
    youtube=build('youtube','v3',credentials=credentials,cache_discovery=False)
    channel=youtube.channels().list(part='id,snippet,contentDetails',mine=True).execute()['items']
    if len(channel)!=1 or channel[0]['id']!=target:
        raise RuntimeError('Authenticated channel does not match the new channel ID; upload blocked')
    if channel[0]['snippet']['title'].strip().casefold()!='world cup chronicles':
        raise RuntimeError('Authenticated channel title is not World Cup Chronicles; upload blocked')
    if os.getenv('UPLOAD_CHECK_ONLY')=='1':
        print('New World Cup Chronicles channel connection verified.');return
    video=OUT/'episode.mp4'; metadata=json.loads((OUT/'metadata.json').read_text());quality=json.loads((OUT/'quality.json').read_text());credits=json.loads((OUT/'credits.json').read_text())
    if quality.get('production_version') != (7 if metadata.get('year')==1930 else 5):
        raise RuntimeError('Old preview rejected: generate and review a film with the current production version')
    actual=verify(video)
    with video.open('rb') as f: digest=hashlib.file_digest(f,'sha256').hexdigest()
    if digest!=quality['sha256'] or not quality.get('quality_gate_passed') or not quality.get('captions_added') or quality.get('year')!=metadata['year']:
        raise RuntimeError('Preview content or quality metadata mismatch')
    ep=next_episode('auto')
    if ep['year']!=metadata['year'] or ep['number']!=metadata['episode']:
        raise RuntimeError('Publish the next chronological episode first')
    if len(credits)<(11 if ep['year']=='intro' else 6 if ep['year']==1930 else 4): raise RuntimeError('Missing source credits')
    question=metadata.get('question','')
    if not question or question!=quality.get('viewer_question') or question not in metadata['description']:
        raise RuntimeError('Missing or inconsistent viewer question; regenerate preview')
    title=metadata['title'];description=metadata['description']
    marker=f'World Cup Chronicles EP{metadata["episode"]:02d}'
    if not title.startswith(marker) or len(title)>100 or len(description.encode('utf-8'))>5000:
        raise RuntimeError('Title or source-credit description exceeds YouTube limit; review metadata')
    playlist=channel[0]['contentDetails']['relatedPlaylists']['uploads']
    token=None
    while True:
        data=youtube.playlistItems().list(part='snippet',playlistId=playlist,maxResults=50,pageToken=token).execute()
        for item in data.get('items',[]):
            previous=item['snippet'].get('title','')
            if previous.casefold().startswith(marker.casefold()) or previous.casefold()==title.casefold():
                raise RuntimeError('An episode with this number/title is already present on YouTube. No duplicate upload.')
        token=data.get('nextPageToken')
        if not token:break
    body={'snippet':{'title':title,'description':description,'categoryId':'17','tags':['World Cup','Football History','World Cup Chronicles',str(ep['year'])],'defaultLanguage':'en'},'status':{'privacyStatus':'public','selfDeclaredMadeForKids':False}}
    request=youtube.videos().insert(part='snippet,status',body=body,media_body=MediaFileUpload(str(video),mimetype='video/mp4',chunksize=8*1024*1024,resumable=True))
    response=None
    while response is None:
        status,response=request.next_chunk(num_retries=2)
        if status:print('Uploading',round(status.progress()*100),'%',flush=True)
    video_id=response['id']; privacy=response.get('status',{}).get('privacyStatus','unknown')
    history=ROOT/'upload_history.json'; records=json.loads(history.read_text()); records[str(ep['year'])]={'video_id':video_id,'title':title,'privacy':privacy,'preview_sha256':digest,'question':question,'published_at':datetime.now(timezone.utc).isoformat()};write(history,records)
    print('YouTube video:',f'https://youtu.be/{video_id}', 'privacy:',privacy,flush=True)
    try: youtube.thumbnails().set(videoId=video_id,media_body=MediaFileUpload(str(OUT/'thumbnail.jpg'),mimetype='image/jpeg')).execute()
    except Exception as e: print('Thumbnail warning:',type(e).__name__)
    if privacy!='public':print('WARNING: API did not report public visibility. Check YouTube Studio; history prevents duplicate upload.')

if __name__=='__main__':main()

