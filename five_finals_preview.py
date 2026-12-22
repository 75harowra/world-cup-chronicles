import asyncio, json, math, hashlib, subprocess, re, time, urllib.parse, wave
from pathlib import Path
import edge_tts
import numpy as np
from PIL import Image,ImageDraw,ImageFont
import production as p

W,H,FPS=1920,1080,30
WORK=Path('five_finals_work'); OUT=Path('five_finals_output'); WORK.mkdir(exist_ok=True);OUT.mkdir(exist_ok=True)
F='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'; B='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
GOLD=(245,203,87); WHITE=(249,249,245); NAVY=(8,17,29)
def bern(n):return f'Fussball-Weltmeisterschaft 1954 (Com M03-0108-005-{n:04d}).jpg'
def arg(s):return 'Argentina 3-3 Francia - Copa Mundial 2022 - '+s+'.jpg'
def ger(n):return f'Germany and Argentina face off in the final of the World Cup 2014 {n:02d}.jpg'
# Each shot references the actual match or explicitly marked original score graphic.
# Tuples: narration, on-screen fact, one or more verified archive photograph choices.
CHAPTERS=[(25,'','THE FIVE GREATEST WORLD CUP FINALS EVER',[
('The greatest World Cup final ever... is only number two on this list.','FIVE FINALS. ONE NUMBER ONE.', ['Germany lifts the 2014 FIFA World Cup.jpg']),
('And number one? Most of you have never even seen it.','AN UNFORGETTABLE COMEBACK',[bern(12)]),
("We're ranking the five finals that had everything. Drama, heartbreak, and moments that changed football forever. Let's start.",'DRAMA. HEARTBREAK. HISTORY.', ['Pele celebrating 1970.jpg'])]),
(55,'#5  |  BERLIN 2006','ITALY vs FRANCE',[
('Number five. Germany, 2006. Italy against France.','ITALY  /  FRANCE',['Football-stadium-berlin.jpg','Italy vs France 2006 2.jpg']),
('Zinedine Zidane, in the last match of his career, scores a Panenka in a World Cup final. A Panenka. Against Buffon.','7′  •  ZIDANE PENALTY',['Italy vs France - FIFA World Cup 2006 final - Lilian Thuram and Zinedine Zidane.jpg','Thuram and Zidane in world cup final 2006.png']),
('Italy equalise. Extra time. Tired legs, cramp, fear.','19′  •  1–1',['2006 FIFA World Cup - Italy - Buffon, Materazzi and Perrotta (edited).jpg','Italy vs France 2006.jpg']),
('Then, out of nowhere, Zidane headbutts Materazzi in the chest. Red card.','110′  •  RED CARD',[]),
('The greatest player on the pitch walks past the trophy... and never touches it.','ZIDANE SENT OFF',['Henry in world cup final 2006.jpg']),
('Italy win on penalties. France lose their hero and the cup in the same night. Great final? Yes. But the next one broke a whole country.','ITALY 1–1 FRANCE  |  5–3 ON PENALTIES',['Italy vs France - FIFA World Cup 2006 final - Fabio Grosso.jpg','Italy vs France - FIFA World Cup 2006 final - Gennaro Gattuso.jpg'])]),
(55,'#4  |  RIO 2014','GERMANY vs ARGENTINA',[
("Number four. Brazil, 2014. Germany against Argentina. Messi's chance. One match to silence every critic forever.",'THE MARACANÃ',['Panorama Maracaná Stadium - 140713--jikatu (14642972856).jpg',ger(1)]),
('Higuaín misses a gift. Messi drags his shot wide. Palacio chips it over Neuer... and wide of the goal.','MISSED CHANCES',['Jorge Nicolás "El Pipa" Higuaín at the 2014 FIFA World Cup Final - 140713-8730-jikatu (14479315069).jpg',ger(11)]),
('Then, in the 113th minute, a 22-year-old substitute named Mario Götze controls the ball on his chest and volleys it in.','113′  •  MARIO GÖTZE',['Goldegotze.jpg','Götze kicks the match winning goal.jpg']),
('Germany champions. Messi walks past the trophy, staring at it.','GERMANY 1–0 ARGENTINA',['Germany champions 2014 FIFA World Cup.jpg','Germany players celebrate winning the 2014 FIFA World Cup.jpg']),
("That image haunted Argentina for eight years. Until... well, we'll get to that.",'EIGHT YEARS OF WAITING',['Lionel Messi in tears after the final.jpg','Lionel Messi World Cup final - 140713-9163-jikatu .jpg'])]),
(55,'#3  |  MEXICO CITY 1970','BRAZIL vs ITALY',[
("Number three. Mexico, 1970. Brazil against Italy. This wasn't just a final. This was art.",'THE BEAUTIFUL GAME',['Brazil national team 1970.jpg','Equipo Brasil - El Gráfico 2646.jpg']),
('Pelé rises and heads in the opener. Italy equalise. Then Brazil simply take over.','18′  •  PELÉ  |  HALF TIME 1–1',['Brazil v italy 1970 06.jpg','Pele con brasil.jpg']),
('Gérson scores. Jairzinho scores. And then comes the goal you have seen a thousand times.','BRAZIL 3–1 ITALY',['Brazil v italia 1970 02.jpg','Brazil v italia 1970 01.jpg']),
("Clodoaldo dances past four Italians. Rivelino, Jairzinho, Pelé... and Pelé doesn't shoot. He just rolls it into space.",'THE TEAM GOAL',['Brazil v italia 1970 04.jpg','Brazil v italia 1970 03.jpg']),
('Carlos Alberto arrives like a train. Four-one. Many people still call this the greatest team ever. And this was their masterpiece.','86′  •  CARLOS ALBERTO  |  4–1',['Brazil v italia 1970 05.jpg','Carlos Alberto 1970.jpg'])]),
(70,'#2  |  LUSAIL 2022','ARGENTINA vs FRANCE',[
('Number two. Qatar, 2022. Argentina against France. For 80 minutes, it was a coronation.','WORLD CUP FINAL • LUSAIL',['2022 wc final 01.jpg']),
('Messi scores. Di María scores. Argentina are cruising.','ARGENTINA 2–0 FRANCE',[arg('Messi patea un penal')]),
('Then Mbappé scores twice in 97 seconds. Two-two. Chaos.','80′–81′  •  2–2',['2022 wc final 04.jpg','2022 wc final 03.jpg']),
("Extra time. Messi scores again. Argentina think it's done.",'108′  •  3–2',[]),
('Mbappé completes his hat-trick from the penalty spot. Three-three.','118′  •  3–3',['2022 wc final 05.jpg','2022 wc final 06.jpg']),
('And in the 123rd minute, Kolo Muani is through, one on one... and Emi Martínez saves it with his leg.','123′  •  THE SAVE',[]),
('Penalties. Messi finally lifts it. Mbappé scores a hat-trick in a final and still loses.','ARGENTINA 3–3 FRANCE  |  4–2 ON PENALTIES',[arg('Montiel patea el penal de la victoria'),arg('Argentina campeón')]),
('So how is this not number one? Because number one had a bigger shock, a bigger comeback, and it changed history.','WHY NOT NUMBER ONE?',[arg('Celebración de victoria')])]),
(50,'#1  |  BERN 1954','WEST GERMANY vs HUNGARY',[
('Number one. Switzerland, 1954. West Germany against Hungary. Hungary were unbeatable. Four years without a defeat.','THE MIRACLE OF BERN',[bern(24)]),
('They had already beaten Germany eight-three in this same tournament. Eight minutes in, Hungary lead two-nil. Game over, right? Wrong.','8′  •  HUNGARY 2–0 WEST GERMANY',[bern(6)]),
('Germany score. Then score again. Two-two.','18′  •  2–2',[bern(2)]),
('Rain pouring down, and Germany are wearing screw-in studs they can change for the mud. Hungary are slipping everywhere.','RAIN IN BERN',[bern(22)]),
('Six minutes left. Helmut Rahn shoots from the edge of the box. Three-two. The Miracle of Bern.','84′  •  HELMUT RAHN',[bern(13),bern(11)]),
('The greatest team in the world lost. A country still recovering from war found its pride again. No final has ever meant more.','WEST GERMANY 3–2 HUNGARY',[bern(21)])]),
(20,'','YOUR NUMBER ONE?',[
('So, did we get it right? Is 2022 really only number two? Or is it the greatest final of all time?','2022 OR 1954?',[arg('Argentina campeón'),bern(15)]),
("Tell me your number one in the comments. And if you want the five worst finals ever... that's coming next.",'TELL US YOUR NUMBER ONE',[])])]

SOURCES=['https://www.fifa.com/en/articles/zinedine-zidane-france-five-memorable-matches','https://www.fifa.com/en/tournaments/mens/worldcup/canadamexicousa2026/articles/world-cup-finals-best-images-photographs','https://www.fifa.com/pt/articles/historia-brasil-finais-copa-mundo-fifa','https://www.fifa.com/en/tournaments/mens/worldcup/qatar2022/articles/france-argentina-lionel-messi-kylian-mbappe-fifa-world-cup-qatar-2022','https://www.fifa.com/en/tournaments/mens/worldcup/articles/west-germany-hungary-1954-final']

def font(n,b=True):return ImageFont.truetype(B if b else F,n)
def ff(*args):p.ff(*args)
def stamp(s):
    n=round(s*1000);return f'{n//3600000:02d}:{n//60000%60:02d}:{n//1000%60:02d},{n%1000:03d}'
def meta_text(meta,k):return p.text(meta.get(k,{}).get('value'))
credits=[]; used=set(); fails=[]
def photo(choices):
    for name in choices:
      if name in used:continue
      try:
        data=p.request(p.COMMONS,{'action':'query','titles':'File:'+name,'prop':'imageinfo','iiprop':'url|mime|size|extmetadata','format':'json'})
        page=next(iter(data['query']['pages'].values()));info=page['imageinfo'][0];meta=info['extmetadata'];lic=p.license_ok(meta)
        artist=meta_text(meta,'Artist'); restriction=meta_text(meta,'Restrictions')
        if not lic or (not artist and lic[0]!='Public domain') or (restriction and restriction.lower() not in ('none',)) or info['mime']!='image/jpeg' and info['mime']!='image/png':raise ValueError('license or mime not usable')
        if urllib.parse.urlsplit(info['url']).hostname!='upload.wikimedia.org':raise ValueError('non-Commons asset')
        raw=p.request(info['url'],binary=True);digest=hashlib.sha256(raw).hexdigest();src=WORK/(digest[:18]+('.png' if info['mime']=='image/png' else '.jpg'));src.write_bytes(raw)
        with Image.open(src) as im:im.verify()
        if any(c['sha256']==digest for c in credits):raise ValueError('duplicate image')
        used.add(name);credit={'title':name,'creator':artist or 'Unknown photographer','license':lic[0],'license_url':lic[1],'source':info['descriptionurl'],'sha256':digest,'note':'Historical still; cropped, animated and captioned. BY-SA image adaptations retain source license.'};credits.append(credit)
        print('ARCHIVE',name,lic[0],flush=True);return src,credit
      except Exception as e:
        print('SKIP',name,str(e),flush=True);fails.append({'asset':name,'reason':str(e)})
    return None,None

async def speak(i,text):
    dest=WORK/f'voice_{i:02}.mp3';events=[]
    for attempt in range(3):
      try:
        events=[]
        communicate=edge_tts.Communicate(text,'en-US-GuyNeural',rate='-12%',pitch='-6Hz',boundary='WordBoundary')
        with dest.open('wb') as f:
          async for item in communicate.stream():
            if item['type']=='audio':f.write(item['data'])
            elif item['type']=='WordBoundary':events.append((item['offset']/1e7,item['duration']/1e7,item['text']))
        dur=p.duration(dest)
        if dur<1:raise ValueError('short voice')
        return dest,dur,events
      except Exception as exc:
        print('TTS retry',i,attempt,str(exc),flush=True)
        if attempt==2:raise
        await asyncio.sleep(attempt+1)

async def get_voices(beats):
    semaphore=asyncio.Semaphore(3)
    async def one(i,beat):
        async with semaphore:return await speak(i,beat[0])
    return await asyncio.gather(*(one(i,b) for i,b in enumerate(beats)))

def wraptext(d,text,maxw,size,b=True):
    f=font(size,b);lines=[];cur=''
    for word in text.split():
        trial=(cur+' '+word).strip()
        if cur and d.textlength(trial,font=f)>maxw:lines.append(cur);cur=word
        else: cur=trial
    if cur:lines.append(cur)
    return lines,f

def overlay(i,chapter,title,fact,credit,graphic=False):
    pic=Image.new('RGBA',(W,H),(0,0,0,0));d=ImageDraw.Draw(pic)
    # Deliberate dark letterbox-free edit treatment; gradient protects top labels and bottom captions.
    for y in range(370):d.line((0,y,W,y),fill=(5,13,22,round(210*(1-y/370)**1.5)))
    for y in range(790,H):d.line((0,y,W,y),fill=(5,13,22,round(185*((y-790)/290)**1.25)))
    if chapter:
        d.rounded_rectangle((62,54,510,112),radius=10,fill=(9,22,33,230));d.text((80,66),chapter,font=font(32),fill=GOLD)
        d.text((62,134),title,font=font(49),fill=WHITE,stroke_width=1,stroke_fill=(3,8,15))
        d.rectangle((64,205,158,210),fill=GOLD)
        if not graphic:
            lines,f=wraptext(d,fact,1780,41)
            for k,line in enumerate(lines):d.text((64,235+50*k),line,font=f,fill=WHITE,stroke_width=2,stroke_fill=NAVY)
    else:
        if not graphic:
            lines,f=wraptext(d,title,1500,70)
            for k,line in enumerate(lines):d.text((64,84+80*k),line,font=f,fill=WHITE,stroke_width=2,stroke_fill=NAVY)
            d.text((64,84+80*len(lines)+15),fact,font=font(35),fill=GOLD,stroke_width=1,stroke_fill=NAVY)
    if credit:
        label=f"ARCHIVE PHOTO  •  {credit['license']}"
        d.text((W-50,48),label,font=font(24,False),anchor='rt',fill=WHITE,stroke_width=1,stroke_fill=NAVY)
    else:d.text((W-50,48),'EDITORIAL GRAPHIC',font=font(24,False),anchor='rt',fill=WHITE)
    path=WORK/f'overlay_{i}.png';pic.save(path);return path

def graphic(i,chapter,title,fact):
    im=Image.new('RGB',(W,H),NAVY);d=ImageDraw.Draw(im)
    for y in range(H):
        f=y/H;d.line((0,y,W,y),fill=(int(10+8*f),int(24+20*f),int(38+30*f)))
    # A pitch motif, an original editorial diagram rather than a reconstructed action.
    d.rounded_rectangle((160,220,1760,825),radius=50,outline=(57,80,95),width=4)
    d.line((960,220,960,825),fill=(57,80,95),width=4);d.ellipse((775,338,1145,708),outline=(57,80,95),width=4)
    d.rectangle((160,330,435,715),outline=(57,80,95),width=3);d.rectangle((1485,330,1760,715),outline=(57,80,95),width=3)
    d.rounded_rectangle((210,355,1710,670),radius=24,fill=(12,28,44),outline=(111,135,150),width=2)
    lines,f=wraptext(d,fact,1400,65)
    for j,line in enumerate(lines):d.text((960,510+(j-(len(lines)-1)/2)*86),line,font=f,fill=GOLD,anchor='mm')
    if not chapter:d.text((960,291),title,font=font(60),fill=WHITE,anchor='mm')
    path=WORK/f'graphic_{i}.jpg';im.save(path,quality=95);return path

def shot(i,src,ov,frames,graphic=False):
    out=WORK/f'shot_{i:02}.mp4';z=0.035 if graphic else 0.075
    # Crop-to-fill: no postage-stamp images or black borders.
    vf=f"[0:v]scale=2560:1440:force_original_aspect_ratio=increase:force_divisible_by=2,crop=2560:1440:(iw-2560)/2:(ih-1440)*0.36,zoompan=z='1+{z}*on/{max(frames-1,1)}':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d={frames}:s=1920x1080:fps=30,setsar=1[v];[v][1:v]overlay=0:0:format=auto,format=yuv420p"
    ff('-i',src,'-i',ov,'-filter_complex_threads',2,'-filter_complex',vf,'-frames:v',frames,'-an','-c:v','libx264','-preset','veryfast','-crf','20','-pix_fmt','yuv420p','-movflags','+faststart',out)
    return out

def captions(events,text,dur,tempo,offset,local_limit):
    # Word-boundary timing from the same narration stream (fallback proportional if service omits events).
    if not events:
        words=text.split();events=[(dur*j/len(words),dur/len(words),w) for j,w in enumerate(words)]
    ans=[]; group=[]
    def push():
        if not group:return
        start=offset+group[0][0]/tempo;end=offset+(group[-1][0]+group[-1][1])/tempo+.16
        if end>local_limit:end=local_limit
        if end>start+.12:ans.append((start,end,' '.join(x[2] for x in group)))
    for event in events:
        group.append(event)
        n=' '.join(x[2] for x in group)
        if len(group)>=8 or len(n)>=44 or (event[2].endswith(('.', '?','!')) and len(group)>=3):push();group=[]
    push();return ans

def music():
    # An original understated ambient underscore, no borrowed recording.
    sr=24000; total=330*sr;arr=np.zeros(total,dtype=np.float32)
    prog=[(55.0,65.41,82.41),(49.0,58.27,73.42),(43.65,55.0,65.41),(41.20,51.91,61.74)]
    for k,start in enumerate(range(0,330,10)):
        dur=min(10,330-start);t=np.arange(dur*sr)/sr;env=np.minimum(1,t/1.1)*np.minimum(1,(dur-t)/1.1)
        notes=prog[k%4]; pad=sum((np.sin(2*np.pi*f*t)+.21*np.sin(2*np.pi*(f*2.002)*t)) for f in notes)*.017
        pulse=(np.sin(2*np.pi*52*t)*np.exp(-5*(t%1.25)))*.026
        arr[start*sr:(start+dur)*sr]+=(pad+pulse)*env
    dest=WORK/'underscoring.wav'
    with wave.open(str(dest),'wb') as out:out.setnchannels(1);out.setsampwidth(2);out.setframerate(sr);out.writeframes((np.clip(arr,-1,1)*32767).astype('<i2').tobytes())
    return dest

def main():
    beats=[b for _,_,_,bs in CHAPTERS for b in bs];print('BEATS',len(beats),'WORDS',sum(len(b[0].split()) for b in beats),flush=True)
    voices=asyncio.run(get_voices(beats));i=0;elapsed=0;video_parts=[];audio_parts=[];subs=[];report=[]
    for target,chapter,title,bs in CHAPTERS:
        v=voices[i:i+len(bs)];rawsum=sum(x[1] for x in v);budget=target-len(bs)*.4
        # Keep natural speaking tempo; if spare time remains, use evenly distributed editorial beats.
        tempo=max(.86,min(1.09,rawsum/budget));natural=[x[1]/tempo for x in v]
        if sum(natural)>target-.12*len(bs):tempo=rawsum/(target-.12*len(bs));natural=[x[1]/tempo for x in v]
        spare=max(0,target-sum(natural));weights=[n+spare/len(bs) for n in natural]
        cumulative=0;used_frames=0
        for j,(narration,fact,names) in enumerate(bs):
            cumulative+=weights[j];end_frames=target*FPS if j==len(bs)-1 else round(cumulative*FPS);frames=end_frames-used_frames;used_frames=end_frames;slot=frames/FPS
            src,credit=photo(names);is_graphic=src is None
            if is_graphic:src=graphic(i,chapter,title,fact)
            ov=overlay(i,chapter,title,fact,credit,is_graphic);video_parts.append(shot(i,src,ov,frames,is_graphic))
            voice,dur,events=voices[i];voice_len=dur/tempo;leading=min(.12,max(0,(slot-voice_len)/2));out_audio=WORK/f'audio_{i:02}.wav'
            ff('-i',voice,'-af',f'atempo={tempo:.8f},adelay={round(leading*1000)}:all=1,apad,atrim=duration={slot:.8f}','-t',f'{slot:.8f}','-ar','48000','-ac','1','-c:a','pcm_s16le',out_audio)
            audio_parts.append(out_audio);subs+=captions(events,narration,dur,tempo,elapsed+leading,elapsed+slot)
            report.append({'chapter':chapter,'start':round(elapsed,3),'duration':slot,'source':credit['title'] if credit else 'Original graphic','narration':narration,'label':fact,'voice_tempo':tempo})
            elapsed+=slot;i+=1
    assert abs(elapsed-330)<0.001
    # A substantial share must be genuine archival media; do not silently substitute generic stock.
    assert len(credits)>=22, f'Only {len(credits)} usable archival photographs; review stopped'
    srt=OUT/'English.srt';srt.write_text('\n\n'.join(f'{j+1}\n{stamp(a)} --> {stamp(min(b,subs[j+1][0]-.02) if j+1<len(subs) else b)}\n{txt}' for j,(a,b,txt) in enumerate(subs))+'\n',encoding='utf-8')
    def concat(paths,name):
        file=WORK/(name+'.txt');file.write_text(''.join(f"file '{x.resolve()}'\n" for x in paths));return file
    raw=WORK/'picture.mp4';ff('-f','concat','-safe',0,'-i',concat(video_parts,'pictures'),'-c','copy',raw)
    narration=WORK/'voice.wav';ff('-f','concat','-safe',0,'-i',concat(audio_parts,'voices'),'-c:a','pcm_s16le',narration)
    mus=music();dest=OUT/'World_Cup_5_Greatest_Finals_5m30s.mp4'
    # Phone-readable captions and voice-forward sound mix; original score is intentionally quiet.
    style="FontName=DejaVu Sans,FontSize=17,Bold=1,PrimaryColour=&H00FFFFFF,OutlineColour=&H00071018,BackColour=&H7A071018,BorderStyle=3,Outline=2,Shadow=0,Alignment=2,MarginV=24,MarginL=45,MarginR=45"
    ff('-i',raw,'-i',narration,'-i',mus,'-filter_complex_threads','2','-filter_complex',f"[0:v]subtitles={srt}:force_style='{style}'[v];[1:a]volume=1.15,alimiter=limit=0.86[voice];[2:a]aresample=48000,volume=0.33[music];[voice][music]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[a]",'-map','[v]','-map','[a]','-t','330','-r','30','-c:v','libx264','-preset','veryfast','-crf','20','-pix_fmt','yuv420p','-c:a','aac','-b:a','160k','-movflags','+faststart',dest)
    probe=p.probe(dest);video=next(s for s in probe['streams'] if s['codec_type']=='video');audio=next(s for s in probe['streams'] if s['codec_type']=='audio');duration=float(probe['format']['duration']);assert (video['width'],video['height'])==(W,H) and abs(duration-330)<.12 and audio['codec_name']=='aac'
    title='The 5 Greatest World Cup Finals Ever — Is 2022 Really Number Two?'
    (OUT/'TITLE.txt').write_text(title+'\n');desc='Five unforgettable World Cup finals, ranked for drama, football and historical significance. Do you agree with our number one? Comment below.\n\n00:00 Intro\n00:25 2006 — Italy vs France\n01:20 2014 — Germany vs Argentina\n02:15 1970 — Brazil vs Italy\n03:10 2022 — Argentina vs France\n04:20 1954 — West Germany vs Hungary\n05:10 Your number one\n\nHistorical still photographs with edited camera motion and original editorial graphics; not live match highlights.\n\nSources:\n'+'\n'.join(SOURCES)+'\n\nPhoto credits (adapted by crop, animation and captions; CC BY-SA adaptations remain under their original license):\n'+'\n'.join(f"{c['title']} — {c['creator']} — {c['license']} {c['license_url']} — {c['source']}" for c in credits)+'\n\n#WorldCup #FootballHistory #WorldCupChronicles\n'
    (OUT/'DESCRIPTION.txt').write_text(desc,encoding='utf-8');(OUT/'credits.json').write_text(json.dumps(credits,ensure_ascii=False,indent=2));(OUT/'shot_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));(OUT/'quality.json').write_text(json.dumps({'duration':duration,'width':video['width'],'height':video['height'],'audio':audio['codec_name'],'archive_photos':len(credits),'graphics':len(beats)-len(credits),'no_publish':True,'sha256':hashlib.sha256(dest.read_bytes()).hexdigest(),'asset_failures':fails},indent=2));
    for t in (3,30,85,140,196,265,321):ff('-ss',t,'-i',dest,'-frames:v',1,'-q:v',3,OUT/f'check_{t:03}.jpg')
    print('VIDEO VERIFIED',duration,len(credits),dest.stat().st_size,flush=True)
if __name__=='__main__':main()
