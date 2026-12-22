"""Video-only preview producer. Never uploads, never falls back to photographs."""
import argparse
import asyncio
import hashlib
import json
import os
import re
import shutil
import subprocess
import urllib.parse
from pathlib import Path

import production as p
import archive_1974 as archive

ROOT=p.ROOT
OUT=ROOT/'output'
WORK=ROOT/'work_video'
FPS=30
PORTRAIT=False
CATALOG=p.read('editorial_catalog.json')
SHORTS=CATALOG['shorts']
CATEGORIES=set(p.read('assistant_assets.json'))-{'dog','london'}

def idea_id(key):
    return CATALOG['aliases'].get(key, SHORTS.get(key,{}).get('idea',key))

def validate_visual_plan(scenes):
    for scene in scenes:
        cats=scene.get('visual_categories')
        if not isinstance(cats,list) or len(cats)!=2 or not all(c in CATEGORIES for c in cats) or cats[0]==cats[1]:
            raise RuntimeError('Missing two distinct reviewed footage categories: '+scene['heading'])
    return scenes


def history():
    return p.read('upload_history.json')


def select_episode(value):
    previous=set(p.read('production_history.json')['previous_episode_previews'])
    if value=='auto':
        for entry in p.read('episodes.json'):
            year=str(entry['year'])
            record=history().get(year,{})
            if year not in previous and not (record.get('video_id') or record.get('manual_published')):
                return p.next_episode(year)
        raise RuntimeError('No unproduced episode remains')
    if value in previous:
        raise RuntimeError('Episode previously produced; refusing duplicate preview. Choose a new edition.')
    return p.next_episode(value)


def select_short(value):
    h=p.read('production_history.json')
    used={idea_id(x) for x in h['previous_short_previews']}
    used.update(h.get('previous_short_ideas',[]))
    for key,story in SHORTS.items():
        if value in ('auto',key) and idea_id(key) not in used:
            validate_visual_plan(story['scenes'])
            return key,story
    raise RuntimeError('Unknown, exhausted, or previously produced idea; no repeat allowed. Add a new sourced editorial brief.')


def normalize(x):
    return ' '.join(re.findall(r'[^\W_]+',str(x).casefold()))


def match_title(title, anchors, year=None):
    value=' '+normalize(title)+' '
    return all(' '+normalize(x)+' ' in value for x in anchors) and (year is None or ' '+str(year)+' ' in value)


def episode_scenes(episode):
    if str(episode['year']) in ('1970','1974'):
        brief=p.read(f"episode_{episode['year']}_video.json")
        scenes,sources=brief['scenes'],brief['sources']
        p.validate_script(scenes)
    else:
        scenes,sources=p.make_script(episode,video_mode=True)
    return validate_visual_plan(scenes),sources


ROLE_SEARCH={
    'crowd':('soccer stadium crowd','crowd'),'fans':('football fans cheering','fans'),
    'match':('soccer match players','soccer'),'training':('football players training','training'),
    'goal':('soccer goalkeeper goal','goal'),'kick':('soccer player kicking ball','kick'),
    'stadium':('aerial football stadium','stadium'),'team':('soccer team huddle','team'),
    'ball':('soccer ball close up','ball'),'skill':('soccer dribbling ball','dribbling')
}

def minimum_source_seconds(need):
    return need * .82 + .15

def search_stock(role,need,used,hashes):
    key=os.environ.get('PEXELS_API_KEY','').strip()
    if not key:return None
    import requests
    import assistant_stadium_short as stock
    query,anchor=ROLE_SEARCH[role]
    for page in (1,2,3):
        try:
            r=requests.get('https://api.pexels.com/v1/videos/search',headers={'Authorization':key},
                           params={'query':query,'size':'medium','orientation':'landscape' if not PORTRAIT else 'portrait','per_page':30,'page':page},timeout=20)
            r.raise_for_status()
            candidates=r.json().get('videos',[])
        except Exception as e:
            print('Stock search unavailable:',type(e).__name__,flush=True);return None
        for item in candidates:
            ident=str(item.get('id',''));url=item.get('url','');slug=urllib.parse.urlsplit(url).path.replace('-',' ')
            if not ident.isdigit() or ident in used or urllib.parse.urlsplit(url).hostname not in {'www.pexels.com','pexels.com'}:continue
            if anchor not in slug.casefold() or not any(x in slug.casefold() for x in ('soccer','football')):continue
            if item.get('duration',0)<minimum_source_seconds(need):continue
            files=sorted(item.get('video_files',[]),key=lambda f:abs((f.get('width') or 0)*(f.get('height') or 0)-1920*1080))
            for f in files:
                link=f.get('link','')
                if (not PORTRAIT and not landscape_dimensions(f.get('width') or 0,f.get('height') or 0)) or f.get('file_type')!='video/mp4' or min(f.get('width') or 0,f.get('height') or 0)<680 or urllib.parse.urlsplit(link).hostname not in {'videos.pexels.com','www.pexels.com'}:continue
                target=WORK/f'pexels_{ident}.mp4'
                try:
                    stock.download(link,target,limit=110*1024*1024)
                    digest=hashlib.sha256(target.read_bytes()).hexdigest()
                    if (not PORTRAIT and not landscape_source(target)) or digest in hashes or p.duration(target)<minimum_source_seconds(need) or not has_motion(target,min(need,p.duration(target)-.15)):continue
                    used.add(ident);hashes.add(digest)
                    return target,{'file':ident,'author':item.get('user',{}).get('name','Pexels contributor'),'license':'Pexels License','license_url':'https://www.pexels.com/license/','page':url,'sha256':digest,'category':role,'note':'Illustrative footage; review before upload.'}
                except Exception:continue
    return None

# Pixabay is a second, independent source for licensed moving football context.
PIXABAY_ROLE_QUERIES={
    'match':('soccer match','football players'),
    'skill':('soccer dribbling','soccer ball skills'),
    'kick':('soccer penalty kick','football kicking ball'),
    'goal':('soccer goal goalkeeper','football goal net'),
    'crowd':('soccer stadium crowd','football fans'),
    'fans':('soccer fans cheering','football supporters'),
    'training':('soccer training','football practice'),
    'stadium':('football stadium','soccer stadium aerial'),
    'team':('soccer team','football team training'),
    'ball':('soccer ball','football ball closeup'),
}
PIXABAY_ROLE_TAGS={
    'match':('match','game','player','players','playing','competition'),
    'skill':('dribbling','dribble','skills','skill','ball','freestyle'),
    'kick':('kick','kicking','penalty','shooting','shot'),
    'goal':('goal','goalkeeper','goalie','net','scoring','penalty'),
    'crowd':('crowd','fans','supporters','spectators','cheering'),
    'fans':('fans','crowd','supporters','spectators','cheering'),
    'training':('training','practice','exercise','workout'),
    'stadium':('stadium','arena','pitch','field'),
    'team':('team','players','training','match'),
    'ball':('ball','soccer ball','football ball'),
}
_PIXABAY_RESULTS={}

def pixabay_relevant(role,tags):
    words=' '+normalize(tags)+' '
    if any(' '+x+' ' in words for x in ('american football','rugby','nfl','fifa game','video game','animation','animated','cartoon','logo','illustration','3d render')):
        return False
    return any(' '+x+' ' in words for x in ('soccer','football')) and any(
        ' '+x+' ' in words for x in PIXABAY_ROLE_TAGS[role])

def search_pixabay(role,need,used,hashes):
    key=os.environ.get('PIXABAY_API_KEY','').strip()
    if not key:return None
    import requests
    import assistant_stadium_short as stock
    for query in PIXABAY_ROLE_QUERIES[role]:
        try:
            if query not in _PIXABAY_RESULTS:
                response=requests.get('https://pixabay.com/api/videos/',params={
                    'key':key,'q':query,'video_type':'film','category':'sports',
                    'safesearch':'true','per_page':30,'min_width':720,'min_height':720},timeout=20)
                if response.status_code!=200:
                    print('Pixabay search HTTP status:',response.status_code,flush=True)
                    return None
                _PIXABAY_RESULTS[query]=response.json().get('hits',[])
            items=_PIXABAY_RESULTS[query]
        except Exception as e:
            print('Pixabay search unavailable:',type(e).__name__,flush=True)
            return None
        for item in items:
            ident=str(item.get('id',''))
            file_id='pixabay:'+ident
            page=item.get('pageURL','')
            if not ident.isdigit() or file_id in used or urllib.parse.urlsplit(page).hostname not in {'pixabay.com','www.pixabay.com'}:continue
            if not pixabay_relevant(role,item.get('tags','')) or item.get('duration',0)<minimum_source_seconds(need):continue
            if item.get('type') not in (None,'film'):continue
            files=list(item.get('videos',{}).values())
            files.sort(key=lambda f:(0 if (not PORTRAIT or (f.get('height') or 0)>(f.get('width') or 0)) else 1,abs((f.get('width') or 0)*(f.get('height') or 0)-1920*1080)))
            for f in files:
                link=f.get('url','');parsed=urllib.parse.urlsplit(link)
                w,h=f.get('width') or 0,f.get('height') or 0
                if parsed.scheme!='https' or parsed.hostname not in {'cdn.pixabay.com','videos.pixabay.com'} or not parsed.path.lower().endswith('.mp4'):continue
                if min(w,h)<680 or (not PORTRAIT and not landscape_dimensions(w,h)) or f.get('size',0)>110*1024*1024:continue
                target=WORK/('pixabay_'+ident+'.mp4')
                try:
                    stock.download(link,target,limit=110*1024*1024)
                    stream=next(s for s in p.probe(target)['streams'] if s['codec_type']=='video')
                    digest=hashlib.sha256(target.read_bytes()).hexdigest()
                    length=p.duration(target)
                    if min(stream['width'],stream['height'])<680 or (not PORTRAIT and not landscape_source(target)) or digest in hashes or length<minimum_source_seconds(need) or not has_motion(target,min(need,length-.15)):
                        target.unlink(missing_ok=True)
                        continue
                    used.add(file_id);hashes.add(digest)
                    print('Verified Pixabay moving clip:',file_id,role,flush=True)
                    return target,{'file':file_id,'author':item.get('user') or 'Pixabay contributor','license':'Pixabay Content License','license_url':'https://pixabay.com/service/license-summary/','page':page,'sha256':digest,'category':role,'note':'Illustrative football footage, not the historical match.'}
                except Exception as e:
                    target.unlink(missing_ok=True)
                    print('Pixabay candidate rejected:',file_id,type(e).__name__,flush=True)
    return None

def find_context(scene,min_seconds,used,hashes):
    cat=scene.get('context_category')
    if not cat: raise RuntimeError('No approved context category')
    # Prefer fresh portrait stock for Shorts when Pixabay is available.
    if PORTRAIT:
        found=search_pixabay(cat,min_seconds,used,hashes)
        if found:return found
    # Use the existing assistant's curated pool, excluding IDs from its previous stadium short.
    import assistant_stadium_short as stock
    previous={'31472382','8939228','40059252','32175871'}  # actual clips in previous stadium preview
    pools=p.read('assistant_assets.json')
    related={'crowd':['fans'],'fans':['crowd'],'match':['training'],'training':['match'],'goal':['kick','match'],'kick':['goal','match','skill'],'stadium':['crowd','match'],'team':['training','match'],'ball':['skill','kick'],'skill':['ball','training','kick']}
    candidates=[(c,x) for c in [cat]+related.get(cat,[]) for x in pools.get(c,[])]
    for actual,(ident,fps,slug) in candidates:
        name=str(ident)
        if name in used or name in previous or (cat=='stadium' and name=='8938604'):continue  # field-only framing is not a stadium establishing shot
        target=WORK/f'pexels_{ident}.mp4'
        rates=list(dict.fromkeys([fps,25,30,24,60]))
        urls=[f'https://videos.pexels.com/video-files/{ident}/{ident}-hd_{width}_{height}_{rate}fps.mp4' for width,height in [(1280,720),(1920,1080)] for rate in rates]
        urls.insert(0,f'https://www.pexels.com/download/video/{ident}/')
        for url in urls:
            try:
                if not target.is_file() or target.stat().st_size==0:stock.download(url,target,limit=110*1024*1024)
                stream=next(x for x in p.probe(target)['streams'] if x['codec_type']=='video')
                sha=hashlib.sha256(target.read_bytes()).hexdigest()
                if (not PORTRAIT and not landscape_source(target)) or min(stream['width'],stream['height'])<680 or p.duration(target)<minimum_source_seconds(min_seconds) or sha in hashes or not has_motion(target,min(min_seconds,p.duration(target)-.15)):break
                used.add(name);hashes.add(sha)
                return target,{'file':name,'author':'Pexels contributor (see source page)','license':'Pexels License','license_url':'https://www.pexels.com/license/','page':f'https://www.pexels.com/video/{slug}-{ident}/','sha256':sha,'category':actual,'requested_category':cat,'note':'Illustrative modern football footage, not archival tournament footage.'}
            except Exception as e:
                target.unlink(missing_ok=True)
                print('Context candidate rejected:',name,type(e).__name__,flush=True)
    found=search_stock(cat,min_seconds,used|previous,hashes)
    if found:
        used.add(found[1]['file']);return found
    if not PORTRAIT:
        found=search_pixabay(cat,min_seconds,used,hashes)
        if found:return found
    generic={
        'crowd':('football supporters','supporters'),'fans':('football fans','fans'),
        'match':('association football match','football'),'training':('football training','training'),
        'goal':('football goal','goal'),'kick':('football penalty kick','kick'),
        'stadium':('football stadium','stadium'),'team':('football team training','team'),
        'ball':('football ball skills','ball'),'skill':('football dribbling','dribbling')}
    query,anchor=generic[cat]
    path,credit=find_video({'heading':scene['heading'],'queries':[query],'anchors':[anchor]},None,min_seconds,used,hashes)
    credit.update(category=cat,note='Illustrative football footage; no claim that this is the narrated historical match.')
    return path,credit


def has_motion(path, seconds):
    frames=[]
    for t in (0.25,seconds/2,seconds-0.25):
        raw=subprocess.check_output(['ffmpeg','-v','error','-ss',str(t),'-i',str(path),'-frames:v','1','-vf','scale=32:32,format=gray','-f','rawvideo','-'],timeout=25)
        frames.append(raw)
    return all(len(x)==1024 for x in frames) and max(sum(abs(a-b) for a,b in zip(frames[0],x))/1024 for x in frames[1:])>=2

def find_video(scene, year, min_seconds, used, hashes):
    """Strict filename relevance is a prefilter, not proof; review real footage before publishing."""
    if scene.get('context_only'):return find_context(scene,min_seconds,used,hashes)
    for query in scene['queries']:
        try:
            data=p.request(p.COMMONS,{'action':'query','list':'search','srnamespace':6,'srsearch':query+' filetype:video','srlimit':20,'format':'json'})
        except Exception as e:
            print('Video search failed:',type(e).__name__,flush=True);continue
        for item in data.get('query',{}).get('search',[]):
            title=item['title']
            if title in used or not re.search(r'\.(webm|ogv|mp4|ogg)$',title,re.I) or not match_title(title,scene['anchors'],year): continue
            if re.search(r'\b(broadcast|highlights|television|trailer|compilation|animation)\b',title,re.I): continue
            try:
                result=p.request(p.COMMONS,{'action':'query','titles':title,'prop':'imageinfo','iiprop':'url|mime|size|extmetadata','format':'json','redirects':1})
                page=next(iter(result['query']['pages'].values()));info=page['imageinfo'][0];meta=info['extmetadata'];lic=p.license_ok(meta)
                author=p.text(meta.get('Artist',{}).get('value'))
                if p.title_key(page['title'])!=p.title_key(title) or not lic or 'BY-SA' in lic[0] or not author or p.text(meta.get('Restrictions',{}).get('value')):continue
                if not info['mime'].startswith('video/') or info['size']>25*1024*1024 or urllib.parse.urlsplit(info['url']).hostname!='upload.wikimedia.org':continue
                content=p.request(info['url'],binary=True);digest=hashlib.sha256(content).hexdigest()
                if digest in hashes:continue
                path=WORK/(digest[:20]+Path(title).suffix);path.write_bytes(content)
                stream=next(s for s in p.probe(path)['streams'] if s['codec_type']=='video')
                if (not PORTRAIT and not landscape_source(path)) or min(stream['width'],stream['height'])<360 or p.duration(path)<min_seconds+0.15:continue
                # Reject static videos by comparing frames at 0.5s, midpoint, and end.
                frame_hashes=[]
                for t in (0.5,min_seconds/2,min_seconds-0.25):
                    raw=subprocess.check_output(['ffmpeg','-v','error','-ss',str(t),'-i',str(path),'-frames:v','1','-vf','scale=32:32,format=gray','-f','rawvideo','-'],timeout=25)
                    frame_hashes.append(raw)
                if any(len(x)!=1024 for x in frame_hashes) or max(sum(abs(a-b) for a,b in zip(frame_hashes[0],x))/1024 for x in frame_hashes[1:])<2:continue
                used.add(title);hashes.add(digest)
                return path,{'file':title,'author':author,'license':lic[0],'license_url':lic[1],'page':info['descriptionurl'],'sha256':digest,'note':'Licensed moving context/archival footage; trimmed, muted, reframed. Verify depicted date and event before publication.'}
            except Exception as e: print('Rejected video:',title,type(e).__name__,flush=True)
    if scene.get('context_category'): return find_context(scene,min_seconds,used,hashes)
    raise RuntimeError('No suitable licensed moving footage for scene '+scene['heading']+'; no still image fallback')


def ass_stamp(t): return p.stamp(t)


def caption_file(caps,headings,portrait,context):
    w,h=(1080,1920) if portrait else (1920,1080)
    styles=[
      'Style: Default,DejaVu Sans,46,&H00FFFFFF,&H000000FF,&H00101010,&H00000000,1,0,0,0,100,100,0,0,1,3,1,2,100,160,365,1',
      'Style: Hook,DejaVu Sans Condensed,104,&H00FFFFFF,&H000000FF,&H00101010,&H00000000,1,0,0,0,86,100,0,0,1,2,1,5,85,110,0,1',
      'Style: Accent,DejaVu Sans,46,&H0046CBF5,&H000000FF,&H00101010,&H00000000,1,0,0,0,100,100,1,0,1,2,0,5,85,110,0,1',
      'Style: Context,DejaVu Sans,26,&H00FFFFFF,&H000000FF,&H00101010,&H00000000,0,0,0,0,100,100,0,0,1,2,0,5,85,85,0,1',
    ] if portrait else [
      'Style: Default,DejaVu Sans,70,&H00FFFFFF,&H000000FF,&H00101010,&H00000000,1,0,0,0,100,100,0,0,3,10,0,2,110,110,62,1',
      'Style: Hook,DejaVu Sans Condensed,60,&H00FFFFFF,&H000000FF,&H00101010,&H00000000,1,0,0,0,95,100,0,0,1,4,1,8,90,90,60,1',
      'Style: Accent,DejaVu Sans,42,&H0046CBF5,&H000000FF,&H00101010,&H00000000,1,0,0,0,100,100,0,0,1,2,1,8,90,90,150,1',
      'Style: Context,DejaVu Sans,29,&H00FFFFFF,&H000000FF,&H00101010,&H00000000,0,0,0,0,100,100,0,0,1,3,1,9,65,65,24,1',
    ]
    header=f'[Script Info]\nScriptType: v4.00+\nPlayResX: {w}\nPlayResY: {h}\nWrapStyle: 0\n[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n'
    header+='\n'.join(styles)+'\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n'
    def line(a,b,sty,s,tag='',layer=1):
        s=str(s).replace(chr(92),'').replace('{','').replace('}','').replace('\n',' ')
        return f'Dialogue: {layer},{ass_stamp(a)},{ass_stamp(b)},{sty},,0,0,0,,{tag}{s}'
    lines=[line(a,b,'Default',s) for a,b,s in caps]
    for a,b,s,accent in headings:
        if portrait:
            lines.append(line(a,b,'Hook',s,r'{\pos(505,1240)\fad(140,100)}'))
            if accent:lines.append(line(a,b,'Accent',accent,r'{\pos(505,1380)\fad(140,100)}'))
        else:
            lines.append(line(a,b,'Hook',s))
            if accent:lines.append(line(a,b,'Accent',accent))
    if portrait:
        lines.append(line(0,30,'Accent','WORLD CUP CHRONICLES',r'{\pos(505,245)\fs31\fsp4\c&HFFFFFF&}'))
        if context:lines.append(line(0,30,'Context','ILLUSTRATIVE FOOTAGE',r'{\pos(505,1710)}'))
    elif context:lines.append(line(0,p.SECONDS,'Context','ILLUSTRATIVE FOOTAGE'))
    path=WORK/'captions.ass';path.write_text(header+'\n'.join(lines)+'\n');return path


def landscape_dimensions(w,h):
    return h>=720 and w>=1280 and 1.33<=w/h<=2.1

def landscape_source(path):
    v=next(x for x in p.probe(path)['streams'] if x['codec_type']=='video')
    rotation=int(v.get('tags',{}).get('rotate',0))
    rotation=next((int(x['rotation']) for x in v.get('side_data_list',[]) if 'rotation' in x),rotation)
    return rotation%180==0 and landscape_dimensions(v['width'],v['height'])

def frame_fill(path, seconds):
    """Reject baked-in uniform dark side/top bands, not naturally dark scenes."""
    for t in (seconds*.15,seconds*.50,seconds*.85):
        raw=subprocess.check_output(['ffmpeg','-v','error','-ss',str(t),'-i',str(path),'-frames:v','1','-vf','scale=160:90,format=gray','-f','rawvideo','-'],timeout=30)
        if len(raw)!=14400: raise RuntimeError('Missing sampled frame')
        def dark_border(xs,ys):
            v=[raw[y*160+x] for y in ys for x in xs]
            return max(v)-min(v)<=11 and sum(v)/len(v)<35
        if ((dark_border(range(8),range(15,75)) and dark_border(range(152,160),range(15,75))) or
            (dark_border(range(20,140),range(5)) and dark_border(range(20,140),range(85,90)))):
            raise RuntimeError('Uniform dark borders detected in '+str(path))

def clip_video(source,target,frames,w,h):
    if h<w and not landscape_source(source):raise RuntimeError('Reject narrow or low-resolution landscape source')
    vf=f'scale={w}:{h}:force_original_aspect_ratio=increase:force_divisible_by=2,crop={w}:{h},setsar=1,fps={FPS}'
    source_duration=p.duration(source);need=frames/FPS
    speed=min(1.0,(source_duration-.10)/need)
    if speed<.82:raise RuntimeError('Source too short; no loop or freeze allowed')
    if speed<1:
        vf=f'setpts=PTS/{speed:.8f},'+vf
    p.ff('-i',source,'-vf',vf, '-frames:v',frames,'-an','-c:v','libx264','-preset','veryfast','-crf','20','-pix_fmt','yuv420p',target)
    if abs(p.duration(target)-frames/FPS)>.12:raise RuntimeError('Incomplete moving clip')
    if w>h:frame_fill(target,frames/FPS)


def verify(path,w,h,seconds):
    data=p.probe(path);v=next(s for s in data['streams'] if s['codec_type']=='video');a=next(s for s in data['streams'] if s['codec_type']=='audio')
    if (v['width'],v['height'])!=(w,h) or v['r_frame_rate']!='30/1' or abs(float(data['format']['duration'])-seconds)>.3 or float(a.get('duration',0))<seconds-.35:raise RuntimeError('Video/audio quality gate failed')
    return {'width':w,'height':h,'duration':float(data['format']['duration']),'audio_verified':True,'captions_added':True}


def render_editorial_motion(scene,target,frames,variant):
    """Original animated tactical illustration, explicitly not match footage."""
    import math
    from PIL import Image,ImageDraw,ImageFont
    W0,H0=960,540
    bold='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
    regular='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
    title=ImageFont.truetype(bold,28);fact=ImageFont.truetype(bold,36);small=ImageFont.truetype(regular,17)
    proc=subprocess.Popen(['ffmpeg','-hide_banner','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','960x540','-r','30','-i','-','-an','-c:v','libx264','-preset','veryfast','-crf','19','-pix_fmt','yuv420p',str(target)],stdin=subprocess.PIPE)
    try:
        for i in range(frames):
            t=i/max(1,frames-1)
            im=Image.new('RGB',(W0,H0),(12,20,29));d=ImageDraw.Draw(im)
            d.text((40,27),'WORLD CUP CHRONICLES  /  1974',font=small,fill=(245,203,70))
            d.text((40,58),scene['heading'],font=title,fill=(242,244,248))
            d.rounded_rectangle((40,108,920,420),radius=12,fill=(24,67,52),outline=(125,165,144),width=2)
            for x in range(40,920,88):d.rectangle((x,110,min(x+44,918),418),fill=(28,75,57))
            d.rectangle((75,130,885,398),outline=(166,194,177),width=2)
            d.line((480,130,480,398),fill=(166,194,177),width=2);d.ellipse((432,216,528,312),outline=(166,194,177),width=2)
            d.rectangle((75,195,180,333),outline=(166,194,177),width=2);d.rectangle((780,195,885,333),outline=(166,194,177),width=2)
            for team,col in [(0,(255,136,35)),(1,(241,240,229))]:
                for n in range(8):
                    base_x=175+(n//3)*110 if team==0 else 785-(n//3)*110
                    base_y=170+(n%3)*94
                    x=base_x+18*math.sin(2*math.pi*t+variant+n*.7+team);y=base_y+10*math.cos(2*math.pi*t+n*.6)
                    d.ellipse((x-10,y-10,x+10,y+10),fill=col,outline=(8,15,20),width=2)
            d.text((40,442),scene['fact'],font=fact,fill=(245,203,70))
            d.text((40,498),'ANIMATED TACTICAL ILLUSTRATION — NOT ORIGINAL MATCH FOOTAGE',font=small,fill=(205,218,226))
            proc.stdin.write(im.tobytes())
        proc.stdin.close()
        if proc.wait(timeout=120):raise RuntimeError('Editorial animation encoding failed')
    except BaseException:
        proc.kill();proc.wait();raise


async def produce(fmt,value,smoke=False):
    global OUT,WORK,PORTRAIT
    if smoke: OUT=ROOT/'smoke_output';WORK=ROOT/'smoke_work'
    p.WORK=WORK
    for folder in (OUT,WORK):
        if folder.exists():shutil.rmtree(folder)
        folder.mkdir()
    portrait=fmt=='short';PORTRAIT=portrait;w,h=(1080,1920) if portrait else (1920,1080);seconds=30 if portrait else 240
    extended=fmt=='episode' and value in ('1974-extended-330','1974-archive-330','1974') and not smoke
    revision=None
    if extended:
        brief=p.read('episode_1974_extended.json')
        previous=p.read('production_history.json')
        if '1974' not in previous['previous_episode_previews'] or brief['revision'] in previous.get('previous_episode_revisions',[]):
            raise RuntimeError('Revision must follow the original verified preview and cannot repeat')
        ep=p.next_episode('1974');key=str(ep['year']);year=ep['year'];title=brief['title'];seconds=brief['duration_seconds'];revision=brief['revision']
        scenes,sources=brief['scenes'],brief['sources']
        p.validate_script(scenes,expected_scenes=16,total_words=(680,800));validate_visual_plan(scenes)
    elif portrait:
        key,story=('fixture',next(iter(SHORTS.values()))) if smoke else select_short(value);scenes=story['scenes'];title=story['title'];sources=story['sources'];year=None
    else:
        ep=select_episode(value);key=str(ep['year']);title=f"World Cup Chronicles EP{ep['number']:02d} | {key}: {ep['angle']}";year=ep['year']
        if smoke:scenes=[{'heading':f'TEST SCENE {i+1}','narration':'Test audio only.'} for i in range(12)];sources=[]
        else:
            scenes,sources=episode_scenes(ep)
            if key=='1974':title=p.read('episode_1974_video.json')['title']
    p.write(OUT/'script.json',{'format':fmt,'id':key,'scenes':scenes,'sources':sources,'test_fixture':smoke})
    # Generate audio first: scene duration follows narration, not arbitrary picture timing.
    speech=[]
    if smoke:
        for i,s in enumerate(scenes,1):
            audio=WORK/f'fixture_{i}.wav';length=seconds/len(scenes)-.85
            p.ff('-f','lavfi','-i',f'sine=frequency={330+i*30}:sample_rate=48000:duration={length}',audio)
            speech.append((audio,[('TEST',0,1),('ONLY',1,2)],length))
    else:
        for i,s in enumerate(scenes,1):speech.append(await p.speak(s,i))
    p.SECONDS=seconds;pace,frame_lengths=p.speech_timing(speech)
    previous={} if smoke else p.read('production_history.json')
    used=set(previous.get('previous_video_ids',[]));hashes=set(previous.get('previous_video_hashes',[]));credits=[];video_parts=[];audio_parts=[];caps=[];headings=[];offset=0;shots=[]
    if extended and len(archive.PLAN)!=len(scenes):raise RuntimeError('Historical plan does not match script')
    for i,(scene,spoken,frames) in enumerate(zip(scenes,speech,frame_lengths),1):
        wav,c=p.render_speech(spoken,pace,frames,i,offset/FPS);audio_parts.append(wav);caps.extend(c)
        # Two distinct moving clips per narrative beat, with short dynamic cuts.
        count=2
        for j in range(count):
            frames_part=round((j+1)*frames/count)-round(j*frames/count)
            if smoke:
                source=WORK/f'fixture_{i}_{j}.mp4';p.ff('-f','lavfi','-i',f'testsrc2=size=1280x720:rate=30:duration={frames_part/FPS+.2}','-c:v','libx264','-preset','ultrafast',source)
                credit={'file':source.name,'note':'SYNTHETIC TEST ONLY'}
            elif extended:
                shot=archive.PLAN[i-1][j]
                source=WORK/f'archive_{i:02d}_{j}.mp4'
                if shot:
                    photo,credit=archive.photo(shot,WORK,used,hashes)
                    archive.motion(photo,source,frames_part)
                else:
                    archive.graphic(scene,i,j,source,frames_part)
                    credit={'file':f'1974-archive-graphic-{i}-{j}','author':'World Cup Chronicles','license':'Original editorial graphic','page':'','editorial_animation':True,'label':'Original fact graphic','note':'Original graphic, not match footage.'}
            else:
                role=scene['visual_categories'][j]
                source,credit=find_context({**scene,'context_category':role,'context_only':True},frames_part/FPS,used,hashes)
            dest=WORK/f'clip_{i:02d}_{j}.mp4'
            if extended:
                shutil.copyfile(source,dest);frame_fill(dest,frames_part/FPS)
            else:
                clip_video(source,dest,frames_part,w,h)
            video_parts.append(dest);credits.append(credit)
            shots.append({'scene':i,'file':credit['file'],'frames':frames_part,'kind':'photo' if credit.get('archive_photo') else ('animation' if credit.get('editorial_animation') else 'video'),'scene_heading':scene['heading'],'category':credit.get('category','fixture'),'label':credit.get('label','')})
        begin=offset/FPS;offset+=frames
        headings.append((begin,offset/FPS if portrait else min(offset/FPS,begin+4),scene['heading'],scene.get('accent',scene.get('fact',''))))
        p.write(OUT/'shot_plan.json',shots);p.write(OUT/'credits.json',credits)
    if len({s['file'] for s in shots})!=len(shots) or sum(s['frames'] for s in shots)!=seconds*FPS:raise RuntimeError('Duplicate video or duration mismatch')
    real_ratio=sum(x['frames'] for x in shots if x['kind']=='video')/(seconds*FPS)
    archive_ratio=sum(x['frames'] for x in shots if x['kind']=='photo')/(seconds*FPS)
    if not smoke and ((extended and archive_ratio<.55) or (not extended and real_ratio<1.0)):raise RuntimeError('Insufficient historical photographs or moving footage')
    p.concat(video_parts,WORK/'picture.mp4','video');p.concat(audio_parts,WORK/'voice.wav','audio')
    subs=caption_file(caps,headings,portrait,not smoke and not extended)
    if extended:
        start=0
        with subs.open('a') as f:
            for shot in shots:
                end=start+shot['frames']/FPS
                label=('ARCHIVE PHOTO • '+shot['label']) if shot['kind']=='photo' else 'EDITORIAL FACT GRAPHIC'
                f.write(f'Dialogue: 2,{ass_stamp(start)},{ass_stamp(end)},Context,,0,0,0,,{label}\n');start=end
    output=OUT/('short.mp4' if portrait else 'episode.mp4')
    music_credit=None;mix=[];audio_filter='[1:a]highpass=f=70,loudnorm=I=-16:TP=-1.5:LRA=7,aresample=48000[a]'
    if not smoke:
        try:
            music,music_credit=p.get_music();mix=['-i',music]
            audio_filter=f'[1:a]highpass=f=70,loudnorm=I=-16:TP=-1.5:LRA=7,aresample=48000[vocal];[2:a]loudnorm=I=-31:TP=-3:LRA=11,aresample=48000,atrim=duration={seconds},afade=t=out:st={seconds-2}:d=2[music];[vocal][music]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.84[a]'
        except Exception as e: print('Licensed music not available; voice-only preview:',type(e).__name__)
    visual_filter=(f'drawbox=x=0:y=1100:w=iw:h=365:color=black@0.60:t=fill,drawbox=x=465:y=1140:w=80:h=5:color=0xF5CB46:t=fill,' if portrait else '')+f'ass={subs}'
    p.ff('-i',WORK/'picture.mp4','-i',WORK/'voice.wav',*mix,'-filter_complex_threads','2','-filter_complex',f'[0:v]{visual_filter}[v];'+audio_filter,'-map','[v]','-map','[a]','-t',seconds,'-c:v','libx264','-preset','veryfast','-crf','20','-pix_fmt','yuv420p','-c:a','aac','-b:a','192k','-movflags','+faststart',output)
    result=verify(output,w,h,seconds);result.update({'production_version':'manual-studio-v3.1','format':fmt,'id':key,'video_ratio':1.0 if not extended else round(real_ratio,4),'archive_photo_ratio':round(archive_ratio,4),'full_frame_gate_passed':True,'real_footage_ratio':round(real_ratio,4),'animation_clips':sum(x['kind']=='animation' for x in shots),'unique_clips':len(shots),'test_fixture':smoke,'quality_gate_passed':False,'technical_gate_passed':True,'editorial_review_required':True,'no_publish':True,'idea':idea_id(key) if portrait else 'episode-'+key,'revision':revision,'sha256':hashlib.sha256(output.read_bytes()).hexdigest()})
    footage_credit_lines=[]
    for credit in credits:
        if credit.get('archive_photo'):
            footage_credit_lines.append(f"{credit['author']} | {credit['license']} {credit['license_url']} | {credit['short_page']} (cropped/animated)")
        elif credit.get('license')=='Pexels License':
            footage_credit_lines.append(f"{credit.get('author','Pexels contributor')} | {credit.get('page','')}")
        else:footage_credit_lines.append(f"{credit.get('author','')} | {credit.get('license','')} | {credit.get('page','')}")
    desc=title+'\n\nIndependent football documentary. Footage is illustrative unless specifically identified as archival. Historical photographs and original graphics, where used, are credited and labeled. No claim of original moving match footage. Watch and share your favorite moment in the comments.\n\nSources:\n'+'\n'.join(sources)+'\n\nFootage credits:\n'+'\n'.join(footage_credit_lines)+'\nStock footage licenses: https://www.pexels.com/license/ and https://pixabay.com/service/license-summary/'+'\n\n#WorldCup #FootballHistory'+(' #Shorts' if portrait else '')
    if music_credit: desc+='\nMusic: '+music_credit['title']+' / '+music_credit['author']+' / '+music_credit['license']+' '+music_credit['license_url']+' / '+music_credit['page']
    p.write(OUT/'music_credit.json',music_credit)
    if not smoke and len(desc.encode('utf-8'))>5000:raise RuntimeError('Credits exceed YouTube description limit')
    p.write(OUT/'metadata.json',{'title':title,'description':desc,'format':fmt,'id':key,'review_required':True,'test_fixture':smoke,'revision':revision,'duration_seconds':seconds})
    (OUT/'TITLE.txt').write_text(title+'\n',encoding='utf-8')
    (OUT/'DESCRIPTION.txt').write_text(desc+'\n',encoding='utf-8')
    (OUT/'captions.ass').write_bytes(subs.read_bytes())
    p.write(OUT/'quality.json',result)
    p.ff('-ss','1','-i',output,'-frames:v','1','-q:v','2',OUT/'thumbnail.jpg')
    if extended:
        from PIL import Image,ImageDraw
        sheet=Image.new('RGB',(960,8*156),(19,32,45));d=ImageDraw.Draw(sheet);t=0
        for k,shot in enumerate(shots):
            thumb=WORK/f'review_{k:02d}.jpg';p.ff('-ss',str(t+shot['frames']/FPS/2),'-i',output,'-frames:v','1','-vf','scale=240:135',thumb)
            x=(k%4)*240;y=(k//4)*156;sheet.paste(Image.open(thumb),(x,y));d.text((x+4,y+136),f'{k+1:02d} / {shot["kind"]}',fill='white');t+=shot['frames']/FPS
        sheet.save(OUT/'scene_review.jpg',quality=92)
    print(json.dumps(result),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--format',choices=['episode','short'],default='short');parser.add_argument('--topic',default='auto');parser.add_argument('--smoke',action='store_true');args=parser.parse_args()
    asyncio.run(produce(args.format,args.topic,args.smoke))




