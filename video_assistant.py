"""Video-only preview producer. Never uploads, never falls back to photographs."""
import argparse
import asyncio
import hashlib
import json
import re
import shutil
import subprocess
import urllib.parse
from pathlib import Path

import production as p

ROOT=p.ROOT
OUT=ROOT/'output'
WORK=ROOT/'work_video'
FPS=30
SHORTS={
 '39-days': {
  'title':'39 Days of Football | World Cup 2026 #Shorts',
  'sources':['https://www.fifa.com/en/tournaments/mens/worldcup/canadamexicousa2026/articles/fifa-world-cup-26-match-schedule-revealed'],
  'scenes':[
   {'heading':'39 DAYS','narration':'Thirty-nine calendar days. The twenty twenty-six World Cup opened on June eleventh and brought football fans together across North America.','context_category':'crowd','queries':['Estadio Azteca video','Azteca stadium video'],'anchors':['azteca']},
   {'heading':'104 MATCHES','narration':'One hundred and four matches. An expanded schedule brought more football action, more teams, and more chances to cheer.','context_category':'match','queries':['BMO Field video','Toronto BMO stadium video'],'anchors':['bmo field']},
   {'heading':'JULY 19','narration':'The final arrived on July nineteenth. Nearly six weeks of football came to a close. What was your favorite World Cup moment?','context_category':'goal','queries':['MetLife Stadium video','Meadowlands MetLife stadium video'],'anchors':['metlife']}
  ]
 }
}

SHORTS.update({
 'every-world-cup': {
  'title':'Brazil: 23 World Cups, Five Titles #Shorts',
  'sources':['https://www.fifa.com/en/tournaments/mens/worldcup/articles/teams-most-wins-titles-trophies'],
  'scenes':[
   {'heading':'23 EDITIONS','narration':'Twenty-three editions, one remarkable record. Brazil appeared at every men’s World Cup through the twenty twenty-six tournament.','queries':['Brazil football supporters world cup video','Brazil fans world cup film'],'anchors':['brazil','fans']},
   {'heading':'5 TITLES','narration':'Five championship victories: nineteen fifty-eight, sixty-two, seventy, ninety-four, and two thousand two. No other nation has won more.','queries':['Brazil football supporters video','Brazil national team fans video'],'anchors':['brazil','supporters']},
   {'heading':'YOUR FAVORITE?','narration':'From one generation to the next, those famous yellow shirts became instantly recognizable. Which Brazilian team is your all-time favorite?','queries':['Brazil football team training video','Brazil national team training video'],'anchors':['brazil','training']}
  ]
 },
 '48-to-1': {
  'title':'48 Teams, Only One Champion | World Cup 2026 #Shorts',
  'sources':['https://www.fifa.com/en/articles/article-fifa-world-cup-2026-mexico-canada-usa-new-format-tournament-football-soccer'],
  'scenes':[
   {'heading':'48 TEAMS','narration':'Forty-eight nations entered the biggest men’s World Cup format ever. They started in twelve groups of four teams each.','queries':['BC Place stadium video','Vancouver BC Place video'],'anchors':['bc place']},
   {'heading':'32 REMAIN','narration':'The best two teams in every group advanced, joined by eight third-place teams. That created the new round of thirty-two.','queries':['AT&T Stadium video','Dallas Cowboys stadium video'],'anchors':['stadium','dallas']},
   {'heading':'ONE CHAMPION','narration':'Then came knockout football, where one defeat could end the dream. Which World Cup format do you prefer, old or new?','queries':['Lumen Field Seattle video','Seattle CenturyLink Field video'],'anchors':['seattle','field']}
  ]
 }
})



# Explicit owner-requested remake; never selected by automatic topic rotation.
REMAKE_ID = '16-stadiums-cinematic-v2'
SHORTS[REMAKE_ID] = {
    'title': '16 Stadiums. 3 Countries. One World Cup. #Shorts',
    'sources': ['https://www.fifa.com/en/articles/fifa-to-announce-host-cities-for-fifa-world-cup-2026',
                'https://www.fifa.com/en/tournaments/mens/worldcup/canadamexicousa2026/articles/watch-host-cities-2026-world-cup-video'],
    'scenes': [
        {'heading':'16 STADIUMS','accent':'ONE WORLD CUP', 'narration':'Sixteen stadiums across three countries. The twenty twenty-six World Cup brought the biggest football tournament in history to North America.', 'context_category':'stadium','context_only':True},
        {'heading':'11 • 3 • 2','accent':'USA  /  MEXICO  /  CANADA','narration':'Eleven venues in the United States, three in Mexico, and two in Canada. For the first time, three nations shared hosting duties.', 'context_category':'stadium','context_only':True},
        {'heading':'WHICH STADIUM?', 'accent':'TELL US IN THE COMMENTS','narration':'From giant arenas to unforgettable crowds, sixteen cities welcomed the world. Which host stadium was your favorite? Tell us in the comments.', 'context_category':'crowd','context_only':True}
    ]
}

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
    used=set(h['previous_short_previews'])
    for key in SHORTS:
        if value in ('auto',key) and key not in used and not (value=='auto' and key==REMAKE_ID):
            return key,SHORTS[key]
    raise RuntimeError('Unknown or previously produced short; no repeat allowed')


def normalize(x):
    return ' '.join(re.findall(r'[^\W_]+',str(x).casefold()))


def match_title(title, anchors, year=None):
    value=' '+normalize(title)+' '
    return all(' '+normalize(x)+' ' in value for x in anchors) and (year is None or ' '+str(year)+' ' in value)


def episode_scenes(episode):
    scenes,sources=p.make_script(episode)
    for scene in scenes:
        # Require specific edition evidence in the video's filename, not generic football.
        query=scene.get('query','')
        tokens=[x for x in normalize(query).split() if len(x)>2 and x not in {'fifa','world','cup','football','soccer','match','final','stadium',str(episode['year'])}]
        if not tokens:
            raise RuntimeError('No specific video search terms for '+scene['heading'])
        scene['queries']=[query+' video',query+' film']
        scene['anchors']=list(dict.fromkeys(tokens))[:2]
    return scenes,sources


def find_context(scene,min_seconds,used,hashes):
    cat=scene.get('context_category')
    if not cat: raise RuntimeError('No approved context category')
    # Use the existing assistant's curated pool, excluding IDs from its previous stadium short.
    import assistant_stadium_short as stock
    previous={'31472382','8939228','40059252','32175871'}  # actual clips in previous stadium preview
    pools=p.read('assistant_assets.json')
    related={'crowd':['stadium'],'match':['training','skill'],'goal':['kick','ball'],'stadium':['crowd']}
    candidates=[x for c in [cat]+related.get(cat,[]) for x in pools[c]]
    for ident,fps,slug in candidates:
        name=str(ident)
        if name in used or name in previous or (cat=='stadium' and name=='8938604'):continue  # field-only framing is not a stadium establishing shot
        target=WORK/f'pexels_{ident}.mp4'
        rates=list(dict.fromkeys([fps,25,30,24,60]))
        urls=[f'https://videos.pexels.com/video-files/{ident}/{ident}-hd_{width}_{height}_{rate}fps.mp4' for width,height in [(1280,720),(1920,1080)] for rate in rates]
        urls.insert(0,f'https://www.pexels.com/download/video/{ident}/')
        for url in urls:
            try:
                stock.download(url,target,limit=110*1024*1024)
                stream=next(x for x in p.probe(target)['streams'] if x['codec_type']=='video')
                sha=hashlib.sha256(target.read_bytes()).hexdigest()
                if min(stream['width'],stream['height'])<680 or p.duration(target)<min_seconds+.15 or sha in hashes or not has_motion(target,min_seconds):continue
                used.add(name);hashes.add(sha)
                return target,{'file':name,'author':'Pexels contributor (see source page)','license':'Pexels License','license_url':'https://www.pexels.com/license/','page':f'https://www.pexels.com/video/{slug}-{ident}/','sha256':sha,'note':'Illustrative modern football footage, not the actual 2026 event.'}
            except Exception as e: print('Context candidate rejected:',name,type(e).__name__,flush=True)
    if scene.get('context_only'):raise RuntimeError('No valid licensed moving clip for '+scene['heading'])
    generic={'crowd':(['football supporters','soccer crowd'],['supporters']),'match':(['association football match','soccer match'],['football']),'goal':(['football goal','soccer goal'],['goal'])}
    queries,anchors=generic[cat]
    return find_video({'heading':scene['heading'],'queries':queries,'anchors':anchors},None,min_seconds,used,hashes)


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
                if min(stream['width'],stream['height'])<360 or p.duration(path)<min_seconds+0.15:continue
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
      'Style: Default,DejaVu Sans,62,&H00FFFFFF,&H000000FF,&H00101010,&H00000000,1,0,0,0,100,100,0,0,1,5,1,2,85,160,75,1',
      'Style: Hook,DejaVu Sans,88,&H00FFFFFF,&H000000FF,&H00101010,&H00000000,1,0,0,0,100,100,0,0,1,6,2,8,90,90,65,1',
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
        else:lines.append(line(a,b,'Hook',s))
    if portrait:
        lines.append(line(0,30,'Accent','WORLD CUP CHRONICLES',r'{\pos(505,245)\fs31\fsp4\c&HFFFFFF&}'))
        if context:lines.append(line(0,30,'Context','ILLUSTRATIVE FOOTAGE',r'{\pos(505,1710)}'))
    path=WORK/'captions.ass';path.write_text(header+'\n'.join(lines)+'\n');return path


def clip_video(source,target,frames,w,h):
    # Portrait uses a full-screen centered crop; landscape preserves the full archival composition.
    vf=(f'scale={w}:{h}:force_original_aspect_ratio=increase:force_divisible_by=2,crop={w}:{h},setsar=1,fps={FPS}' if h>w else f'scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=0x10141b,setsar=1,fps={FPS}')
    p.ff('-i',source,'-vf',vf, '-frames:v',frames,'-an','-c:v','libx264','-preset','veryfast','-crf','20','-pix_fmt','yuv420p',target)
    if abs(p.duration(target)-frames/FPS)>.12:raise RuntimeError('Incomplete moving clip')


def verify(path,w,h,seconds):
    data=p.probe(path);v=next(s for s in data['streams'] if s['codec_type']=='video');a=next(s for s in data['streams'] if s['codec_type']=='audio')
    if (v['width'],v['height'])!=(w,h) or v['r_frame_rate']!='30/1' or abs(float(data['format']['duration'])-seconds)>.3 or float(a.get('duration',0))<seconds-.35:raise RuntimeError('Video/audio quality gate failed')
    return {'width':w,'height':h,'duration':float(data['format']['duration']),'audio_verified':True,'captions_added':True}


async def produce(fmt,value,smoke=False):
    global OUT,WORK
    if smoke: OUT=ROOT/'smoke_output';WORK=ROOT/'smoke_work'
    p.WORK=WORK
    for folder in (OUT,WORK):
        if folder.exists():shutil.rmtree(folder)
        folder.mkdir()
    portrait=fmt=='short';w,h=(1080,1920) if portrait else (1920,1080);seconds=30 if portrait else 240
    if portrait:
        key,story=('39-days',SHORTS['39-days']) if smoke else select_short(value);scenes=story['scenes'];title=story['title'];sources=story['sources'];year=None
    else:
        ep=select_episode(value);key=str(ep['year']);title=f"World Cup Chronicles EP{ep['number']:02d} | {key}: {ep['angle']}";year=ep['year']
        if smoke:scenes=[{'heading':f'TEST SCENE {i+1}','narration':'Test audio only.'} for i in range(12)];sources=[]
        else:scenes,sources=episode_scenes(ep)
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
    for i,(scene,spoken,frames) in enumerate(zip(scenes,speech,frame_lengths),1):
        wav,c=p.render_speech(spoken,pace,frames,i,offset/FPS);audio_parts.append(wav);caps.extend(c)
        # Two distinct moving clips per narrative beat, with short dynamic cuts.
        count=2
        for j in range(count):
            frames_part=round((j+1)*frames/count)-round(j*frames/count)
            if smoke:
                source=WORK/f'fixture_{i}_{j}.mp4';p.ff('-f','lavfi','-i',f'testsrc2=size=480x270:rate=30:duration={frames_part/FPS+.2}','-c:v','libx264','-preset','ultrafast',source)
                credit={'file':source.name,'note':'SYNTHETIC TEST ONLY'}
            else:source,credit=find_video(scene,year,frames_part/FPS,used,hashes)
            dest=WORK/f'clip_{i:02d}_{j}.mp4';clip_video(source,dest,frames_part,w,h);video_parts.append(dest);credits.append(credit)
            shots.append({'scene':i,'file':credit['file'],'frames':frames_part,'kind':'video','scene_heading':scene['heading']})
        begin=offset/FPS;offset+=frames
        if portrait or i==1:headings.append((begin,offset/FPS if portrait else min(offset/FPS,begin+3),scene['heading'],scene.get('accent','')))
        p.write(OUT/'shot_plan.json',shots);p.write(OUT/'credits.json',credits)
    if len({s['file'] for s in shots})!=len(shots) or sum(s['frames'] for s in shots)!=seconds*FPS:raise RuntimeError('Duplicate video or duration mismatch')
    p.concat(video_parts,WORK/'picture.mp4','video');p.concat(audio_parts,WORK/'voice.wav','audio')
    subs=caption_file(caps,headings,portrait,portrait and not smoke)
    output=OUT/('short.mp4' if portrait else 'episode.mp4')
    music_credit=None;mix=[];audio_filter='[1:a]highpass=f=70,loudnorm=I=-16:TP=-1.5:LRA=7,aresample=48000[a]'
    if not smoke:
        try:
            music,music_credit=p.get_music();mix=['-i',music]
            audio_filter=f'[1:a]highpass=f=70,loudnorm=I=-16:TP=-1.5:LRA=7,aresample=48000[vocal];[2:a]loudnorm=I=-31:TP=-3:LRA=11,aresample=48000,atrim=duration={seconds},afade=t=out:st={seconds-2}:d=2[music];[vocal][music]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.84[a]'
        except Exception as e: print('Licensed music not available; voice-only preview:',type(e).__name__)
    visual_filter=(f'drawbox=x=0:y=1100:w=iw:h=365:color=black@0.60:t=fill,drawbox=x=465:y=1140:w=80:h=5:color=0xF5CB46:t=fill,' if portrait else '')+f'ass={subs}'
    p.ff('-i',WORK/'picture.mp4','-i',WORK/'voice.wav',*mix,'-filter_complex_threads','2','-filter_complex',f'[0:v]{visual_filter}[v];'+audio_filter,'-map','[v]','-map','[a]','-t',seconds,'-c:v','libx264','-preset','veryfast','-crf','20','-pix_fmt','yuv420p','-c:a','aac','-b:a','192k','-movflags','+faststart',output)
    result=verify(output,w,h,seconds);result.update({'production_version':'video-only-cinematic-v2','format':fmt,'id':key,'video_ratio':1.0,'unique_clips':len(shots),'test_fixture':smoke,'quality_gate_passed':False,'technical_gate_passed':True,'editorial_review_required':True,'sha256':hashlib.sha256(output.read_bytes()).hexdigest()})
    desc='Independent football documentary. '+('Licensed football context footage, not tournament match broadcasts.' if portrait else 'Licensed archive video; verify every depicted event before posting.')+'\n\nSources:\n'+'\n'.join(sources)+'\n\nCredits:\n'+'\n'.join(f"{c.get('file')} | {c.get('author','')} | {c.get('license','')} {c.get('license_url','')} | {c.get('page','')}" for c in credits)+'\n\n#WorldCup #FootballHistory'+(' #Shorts' if portrait else '')
    if music_credit: desc+='\nMusic: '+music_credit['title']+' / '+music_credit['author']+' / '+music_credit['license']+' '+music_credit['license_url']+' / '+music_credit['page']
    p.write(OUT/'music_credit.json',music_credit)
    if not smoke and len(desc.encode('utf-8'))>5000:raise RuntimeError('Credits exceed YouTube description limit')
    p.write(OUT/'metadata.json',{'title':title,'description':desc,'format':fmt,'id':key,'review_required':True,'test_fixture':smoke})
    p.write(OUT/'quality.json',result)
    p.ff('-ss','1','-i',output,'-frames:v','1','-q:v','2',OUT/'thumbnail.jpg')
    print(json.dumps(result),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--format',choices=['episode','short'],default='short');parser.add_argument('--topic',default='auto');parser.add_argument('--smoke',action='store_true');args=parser.parse_args()
    asyncio.run(produce(args.format,args.topic,args.smoke))

