"""Reviewed historical shot list. No modern stock substitution."""
import hashlib
import urllib.parse
from pathlib import Path
from PIL import Image, ImageOps, ImageDraw, ImageFont
import production as p

def final(n):
    return f'Finale wereldkampioenschap voetbal 1974 in Munchen, West Duitsland tegen Nederla, Bestanddeelnr 927-{n}.jpg'

# Each photograph is either the event described or explicitly dated context.
# None means an original fact graphic, never invented match footage.
PLAN = [
 [(final(3111),'Captains Cruyff and Beckenbauer • Munich final'),('Wereldkampioenschap voetbal 1974 in Munchen supporters omhelsen Duitse spelers, Bestanddeelnr 254-9556.jpg','Munich final • supporters')],
 [None,None],
 [('MichelsCruyffVerhoeff1974.jpg','Rinus Michels and Johan Cruyff • 1974'),('WK 74, Nederland tegen Argentinie 4-0 nr 8, 10 Nederlands elftal, Bestanddeelnr 927-2836.jpg','Dutch team • Argentina match')],
 [('WK 74, Nederland tegen Argentinie 4-0 Cruijff passeert Canrevalli en scoort 1-0, Bestanddeelnr 927-2823.jpg','Cruyff scores against Argentina'),('WK 74, Nederland tegen Argentinie 4-0 Krol (l) heeft uitgehaald voor tweede doe, Bestanddeelnr 927-2820.jpg','Krol • Netherlands versus Argentina')],
 [('NL-HaNA 2.24.01.05 0 927-3019.jpg','Neeskens scores against Brazil'),('WK 74 Nederland tegen Brazilie 2-0, Cruijff heeft gescoord (2-0) Rep juicht, li, Bestanddeelnr 927-3018.jpg','Cruyff scores • Rep celebrates')],
 [(final(3108),'West Germany players after the final'),('Finale wereldkampioenschap voetbal 1974 in Munchen, West Duitsland tegen Nederland 2-1; Neeskens, Beckenbauer, Rep en Breitner.jpg','West Germany and Dutch players • final')],
 [None,None],
 [None,None],
 [(final(3073),'Cruyff brought down • opening penalty'),None],
 [(final(3074),'Neeskens converts the penalty'),None],
 [('Paul Breitner penalty 1974.jpg','Breitner scores the equalizer'),None],
 [None,(final(3084),'1974 final • match context')],
 [(final(3092),'Netherlands versus West Germany • final'),(final(3093),'Netherlands versus West Germany • final')],
 [('WK 74 Nederland tegen Brazilie 2-0, juichende spelers bedanken publiek Links Ru, Bestanddeelnr 927-3022.jpg','Dutch players after Brazil match'),None],
 [('Wereldkampioenschap voetbal 1974 in Munchen supporters omhelsen Duitse spelers, Bestanddeelnr 254-9557.jpg','German players and supporters after the final'),(final(3109),'Munich final • historical photograph')],
 [(final(3120),'Rinus Michels • Munich final'),('WK 74 Nederland tegen Brazilie 2-0, supporters op tribunes juichen, Bestanddeelnr 927-3040.jpg','Dutch supporters • Brazil match')]
]

FACTS = {
 2: [('16 teams','FIRST GROUP STAGE'),('8 teams','SECOND GROUP STAGE'),('2 teams','FINAL')],
 7: [('EAST GERMANY','1'),('WEST GERMANY','0'),('Jürgen Sparwasser','WINNING GOAL')],
 8: [('YUGOSLAVIA','2–0'),('SWEDEN','4–2'),('POLAND','1–0')],
 9: [('KICKOFF','Dutch possession'),('CRUYFF','Fouled in the area'),('PENALTY','Awarded')],
 10:[('NETHERLANDS','1'),('WEST GERMANY','0'),('Johan Neeskens','Penalty')],
 11:[('NETHERLANDS','1'),('WEST GERMANY','1'),('Paul Breitner','Penalty')],
 12:[('NETHERLANDS','1'),('WEST GERMANY','2'),('Gerd Müller','Winning goal')],
 14:[('NETHERLANDS','Movement and passing'),('WEST GERMANY','Finishing and defending'),('FINAL SCORE','1–2')],
}

def photo(shot, work, used, hashes):
    title,label=shot
    data=p.request(p.COMMONS,{'action':'query','titles':'File:'+title,'prop':'imageinfo','iiprop':'url|mime|size|extmetadata','format':'json'})
    page=next(iter(data['query']['pages'].values()))
    info=page['imageinfo'][0]; meta=info['extmetadata']; lic=p.license_ok(meta)
    author=p.text(meta.get('Artist',{}).get('value'))
    if p.title_key(page['title'])!=p.title_key('File:'+title) or not lic or 'BY-SA' in lic[0] or not author or p.text(meta.get('Restrictions',{}).get('value')):
        raise RuntimeError('Archive license not verified: '+title)
    if info['mime']!='image/jpeg' or urllib.parse.urlsplit(info['url']).hostname!='upload.wikimedia.org' or info['width']<1920 or info['height']<1080 or info['width']/info['height']<1.3:
        raise RuntimeError('Unsuitable historical photo: '+title)
    content=p.request(info['url'],binary=True); digest=hashlib.sha256(content).hexdigest()
    if title in used or digest in hashes: raise RuntimeError('Repeated historical photo: '+title)
    src=work/(digest[:20]+'.jpg');src.write_bytes(content)
    with Image.open(src) as im: im.verify()
    used.add(title);hashes.add(digest)
    return src,{'file':title,'author':author,'license':lic[0],'license_url':lic[1],'page':info['descriptionurl'],'short_page':f'https://commons.wikimedia.org/?curid={page["pageid"]}','sha256':digest,'archive_photo':True,'label':label,'note':'Historical photograph; cropped and animated with camera motion, not original moving footage.'}

def motion(src,target,frames):
    # Pre-crop large horizontal archive scan, then slow, smooth 4% camera push.
    p.ff('-i',src,'-vf',f"scale=3840:2160:force_original_aspect_ratio=increase:force_divisible_by=2,crop=3840:2160,zoompan=z='1+0.04*on/{max(frames-1,1)}':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d={frames}:s=1920x1080:fps=30,setsar=1",'-frames:v',frames,'-an','-c:v','libx264','-preset','veryfast','-crf','19','-pix_fmt','yuv420p',target)

def graphic(scene,i,j,target,frames):
    # Historical result/table graphic, as distinct from match footage.
    im=Image.new('RGB',(1920,1080),(42,56,70));d=ImageDraw.Draw(im)
    bold='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
    regular='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
    def font(n,b=True):return ImageFont.truetype(bold if b else regular,n)
    for x in range(-400,2000,110): d.line((x,1080,x+800,0),fill=(48,64,78),width=3)
    d.text((95,225),'WORLD CUP CHRONICLES • 1974',font=font(30),fill=(245,203,70))
    d.rectangle((95,275,1825,279),fill=(245,203,70))
    for k,(a,b) in enumerate(FACTS[i]):
        y=330+k*148
        d.rounded_rectangle((95,y,1825,y+115),radius=18,fill=(30,46,60),outline=(63,83,98),width=2)
        if j==0:
            d.text((130,y+30),a,font=font(44),fill='white')
            d.text((1790,y+57),b,font=font(44),fill=(245,203,70),anchor='rm')
        else:
            d.text((130,y+30),b,font=font(44),fill=(245,203,70))
            d.text((1790,y+57),a,font=font(44),fill='white',anchor='rm')
    d.text((95,815),'1974 • EDITORIAL FACT GRAPHIC',font=font(26,False),fill=(205,218,226))
    src=Path(target).with_suffix('.jpg');im.save(src,quality=95)
    motion(src,target,frames)
