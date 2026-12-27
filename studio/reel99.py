"""Sample reel for lecture 0099: big words on the exact second + one 3D thing for exactly those words. python3 reel99.py OUT.mp4 | python3 reel99.py still t t t"""
import sys,os,math,subprocess,numpy as np,cv2
from PIL import Image,ImageDraw,ImageFont
W,H,FPS,DUR=1080,1920,30,47.2; OBJ=os.environ.get('OBJ','f2'); INK=(27,28,30); GOLD=(178,124,28); GREEN=(12,104,72); RED=(196,40,36)
# start, end, [(word time, text, size, colour)], [(object, appear time, x, base y, height or width px, extra)]
S=[
(0,2.10,[(0,'KECHQURUN',118,INK),(.72,'UXLAGANI',190,GOLD),(1.14,'YOTGANINGDA',118,INK)],[('bed',0,540,1500,960,'')]),
(2.10,5.62,[(2.72,'ALLOH TAOLONING',118,INK),(3.76,'NE‘MATLARIDAN',168,GOLD),(4.30,'UCHTASINI SANAB QO‘Y',104,INK)],[('bread',3.0,250,1390,400,'1'),('jug',3.76,560,1390,390,'2'),('tree',4.30,850,1390,330,'3')]),
(5.62,8.85,[(5.84,'O‘ZINGNI',118,INK),(7.02,'BOSHQALAR BILAN',150,INK),(7.88,'TAQQOSLAMA!',178,RED)],[('sprout1',5.84,285,1510,370,''),('tree',7.02,745,1510,500,''),('cross',7.88,540,1300,300,'')]),
(8.85,11.66,[(9.06,'O‘ZINGNI',118,INK),(9.90,'KECHAGI O‘ZING BILAN',112,GOLD),(10.86,'TAQQOSLA',190,GREEN)],[('sprout1',9.90,290,1510,430,'KECHA'),('sprout2',9.06,780,1510,430,'BUGUN')]),
(11.66,13.95,[(11.86,'YAXSHI TOMONGA',128,INK),(12.76,'O‘STINGMI?',200,GREEN)],[('sprout3',11.86,540,1560,430,'')]),
(13.95,15.95,[(14.16,'BIR YILDA',118,INK),(15.06,'MASHINA',230,GOLD),(15.44,'OLAMAN',118,INK)],[('car',14.02,540,1480,980,'')]),
(15.95,17.22,[(16.10,'IKKI YILDA',118,INK),(16.64,'UY QURAMAN',200,GOLD)],[('house',16.3,540,1520,1000,'')]),
(17.22,18.70,[(17.36,'TO‘RT YILDA',118,INK),(17.84,'BOY BO‘LAMAN',184,GOLD)],[('coins',17.5,540,1530,700,'')]),
(18.70,19.95,[(18.90,'MAQSAD',210,GOLD),(19.34,'QOLSIN',150,INK)],[('target',18.80,540,1540,740,'')]),
(19.95,21.40,[(20.02,'LEKIN...',130,INK),(20.72,'OLIB TASHLA!',190,RED)],[('hourglass',20.02,540,1580,860,''),('cross',20.72,540,1150,470,'')]),
(21.40,25.45,[(21.52,'O‘ZINGGA AYT:',118,INK),(23.16,'MEN KECH QOLGAN',142,INK),(24.34,'EMASMAN',220,GREEN)],[('hourglass',0,540,1590,690,'')]),
(25.45,27.72,[(25.68,'MEN O‘ZIMNING',118,INK),(26.56,'YO‘LIMDAMAN',186,GREEN)],[('path',25.6,540,1560,1000,'')]),
(27.72,29.84,[(27.94,'BUGUNGI VAZIFANI',132,INK),(28.82,'BAJARYAPMAN',186,GREEN)],[('page',27.94,540,1500,640,''),('tick',28.82,700,1430,520,'')]),
(29.84,32.92,[(30.02,'MEN',118,INK),(30.46,'TOMIR OTYAPMAN',164,GOLD),(31.60,'ILDIZIMNI KUCHAYTIRYAPMAN',116,INK)],[('soil',29.9,540,1590,800,''),('roots',30.46,540,1590,800,'wipe')]),
(32.92,34.08,[(33.10,'HARAKAT QILAYLIK',140,GOLD)],[('stairs',33.0,540,1520,900,'')]),
(34.08,34.70,[(34.22,'O‘QIYLIK',230,GOLD)],[('book',34.1,540,1500,900,'')]),
(34.70,35.42,[(34.80,'O‘RGANAYLIK',190,GOLD)],[('bulb',34.72,540,1540,830,'')]),
(35.42,36.80,[(35.52,'TIJORAT QILAYLIK',144,GOLD)],[('shop',35.46,540,1540,820,'')]),
(36.80,37.56,[(36.96,'PUL TOPAYLIK',180,GOLD)],[('coins',36.84,540,1530,700,'')]),
(37.56,38.26,[(37.68,'KUCHLI BO‘LAYLIK',144,GREEN)],[('tree',37.60,540,1560,820,'')]),
(38.26,41.78,[(38.34,'LEKIN',110,INK),(39.26,'BOYLIKKA',200,GOLD),(40.06,'KECH QOLISHDAN QO‘RQIB',100,INK)],[('coins',39.0,320,1545,520,''),('hourglass',40.0,800,1545,620,'')]),
(41.78,45.00,[(41.94,'ALLOHDAN',220,GREEN),(42.34,'KECH QOLMAYLIK',150,INK)],[('mosque',41.8,540,1560,980,'')]),
(45.00,DUR,[(45.1,'ESLARMA.UZ',170,GREEN),(45.35,'YAQINLARINGIZGA YUBORING',84,INK)],[('mosque',0,540,1560,980,'')]),
]
FT={}
def font(s):
    if s not in FT: FT[s]=ImageFont.truetype('anton.ttf',s)
    return FT[s]
cl=lambda x:0. if x<0 else 1. if x>1 else x
def back(x): x=cl(x); return 1+2.2*(x-1)**3+1.2*(x-1)**2
out=lambda x:1-(1-cl(x))**3
OB={}
def obj(n):
    """trimmed picture (premultiplied), soft light shadow; returns rgb*a, a, box of the solid thing"""
    if n in OB: return OB[n]
    a=np.array(Image.open(f'{OBJ}/{n}.png').convert('RGBA')).astype(np.float32); q=a[...,3]; sh=(a[...,:3].max(2)<14)&(q<252)
    h,w=q.shape; ex=np.clip(np.minimum(np.arange(w),w-1-np.arange(w))/(w*.14),0,1); ey=np.clip((h-1-np.arange(h))/(h*.14),0,1); q=np.where(sh,q*(.34+.66*(q/255)**4)*ex[None]*ey[:,None],q)
    rgb=a[...,:3]; g=rgb.mean(2,keepdims=True); rgb=np.clip((g+(rgb-g)*1.22-118)*1.05+116,0,255); rgb[sh]=(40,36,32)
    so=(a[...,3]>200)&~sh; ys=np.where(so.sum(1)>2)[0]; xs=np.where(so.sum(0)>2)[0]; al=q/255
    OB[n]=(rgb*al[...,None],al,(xs[0],ys[0],xs[-1]+1,ys[-1]+1)); return OB[n]
def put(F,n,x,y,size,al=1.,sc=1.,rot=0.,wipe=None):
    if n=='cross': return cross(F,x,y,size,al)
    p,a,(x0,y0,x1,y1)=obj(n); k=size/max(x1-x0,y1-y0)*sc if n in('hourglass','bulb','roots','soil') else size/(x1-x0)*sc
    k=min(k,1000*sc/(y1-y0)); cx=(x0+x1)/2; M=np.float32([[k,0,x-cx*k],[0,k,y-y1*k]]); fl=cv2.INTER_AREA if k<.8 else cv2.INTER_CUBIC
    X0,Y0=int(max(0,x-cx*k)),int(max(0,y-y1*k)); X1,Y1=int(min(W,x-cx*k+p.shape[1]*k)),int(min(H,y-y1*k+p.shape[0]*k))
    if X1<=X0 or Y1<=Y0: return
    M[0,2]-=X0; M[1,2]-=Y0; pp=np.clip(cv2.warpAffine(p,M,(X1-X0,Y1-Y0),flags=fl),0,255); aa=np.clip(cv2.warpAffine(a,M,(X1-X0,Y1-Y0),flags=fl),0,1)*al
    m=al
    if wipe is not None:
        e=np.clip((wipe-(np.arange(Y0,Y1)-(y-(y1-y0)*k))/((y1-y0)*k))/.05,0,1)[:,None]; aa=aa*e; m=al*e[...,None]
    R=F[Y0:Y1,X0:X1]; R[:]=np.clip(R*(1-aa[...,None])+pp*m,0,255)
def cross(F,x,y,s,p):
    L=Image.fromarray(F); d=ImageDraw.Draw(L); r=s/2; q=[((x-r,y-r),(x+r,y+r)),((x+r,y-r),(x-r,y+r))]
    big=Image.new('L',(int(s*1.5)*2,)*2,0); D=ImageDraw.Draw(big); c=big.width/2; w=int(s*.13)*2; R=r*2
    for k,(sx) in enumerate((1,-1)):
        t=cl(p*2-k)
        if t<=0: continue
        a=(c-sx*R,c-R); b=(a[0]+sx*2*R*t,a[1]+2*R*t); D.line([a,b],fill=255,width=w); [D.ellipse([u-w/2,v-w/2,u+w/2,v+w/2],fill=255) for u,v in(a,b)]
    big=big.resize((big.width//2,)*2,Image.LANCZOS); L.paste(Image.new('RGB',big.size,RED),(int(x-big.width/2),int(y-big.height/2)),big); F[:]=np.array(L)
TX={}
def text(s,sz,col):
    k=(s,sz,col)
    if k not in TX:
        while font(sz).getlength(s)>980: sz-=2
        f=font(sz); b=f.getbbox(s,anchor='ls'); im=Image.new('RGBA',(b[2]-b[0]+16,b[3]-b[1]+16),col+(0,)); d=ImageDraw.Draw(im); d.text((8-b[0],8-b[1]),s,font=f,fill=col+(255,),anchor='ls'); cap=-f.getbbox('H',anchor='ls')[1]; TX[k]=(im,cap,8-b[1])
    return TX[k]
def frame(t):
    F=np.full((H,W,3),255,np.uint8); i=max(k for k,s in enumerate(S) if t>=s[0]-1e-6); a,b,ws,os_=S[i]; L=t-a; push=1+.028*L/max(b-a,1.2); gone=cl((b-t)/.06) if i<len(S)-1 and not(i==len(S)-2) else 1
    for j,(n,ta,x,y,size,ex) in enumerate(os_):
        if j==0 and ta>0: ta=a-.10  # the first thing is there from the first moment: no empty screen
        p=(t-ta)/.42 if ta>0 or i==0 else 1
        if i==0: p=1 if ta==0 else p
        if p<=0: continue
        if n=='cross': put(F,n,x,y,size,cl((t-ta)/.34)); continue
        if ex=='wipe': put(F,n,x,y,size,gone,push,wipe=out((t-ta)/2.0)*1.06); continue
        e=back(p) if n!='soil' else 1; put(F,n,x,y+(1-out(p))*50,size,out(p*1.6)*gone,max(.05,(.80+.20*e)*push))
        if ex in('1','2','3','KECHA','BUGUN'):
            im,cap,bl=text(ex,120 if len(ex)<2 else 78,GOLD if ex!='KECHA' else INK); m=im.getchannel('A').point(lambda v,q=out(p*1.3)*gone:int(v*q)); Q=Image.fromarray(F); Q.paste(im,(int(x-im.width/2),1600),m); F[:]=np.array(Q)
    Q=Image.fromarray(F); y=250
    for tw,s,sz,col in ws:
        im,cap,bl=text(s,sz,col); y+=cap; p=(t-tw+.06)/.24
        if i==0 and tw==0: p=1
        if p>0:
            e=back(p); q=out(p*1.5)*gone; r=im; k=.72+.28*e
            if abs(k-1)>.004: r=im.resize((max(1,int(im.width*k)),max(1,int(im.height*k))),Image.BICUBIC)
            m=r.getchannel('A').point(lambda v:int(v*q)) if q<1 else r.getchannel('A'); Q.paste(r,(int(W/2-r.width/2),int(y-cap/2-(bl-cap/2)*k)),m)
        y+=44
    if i<len(S)-1:
        im,_,_=text('eslarma.uz',38,(150,150,152)); Q.paste(im,(int(W/2-im.width/2),1770),im)
    return np.array(Q)
if __name__=='__main__':
    if sys.argv[1]=='still':
        ts=[float(x) for x in sys.argv[2:]]; c=8; z=Image.new('RGB',(c*250+0,((len(ts)+c-1)//c)*446),(120,120,120))
        for k,t in enumerate(ts): z.paste(Image.fromarray(frame(t)).resize((246,438),Image.LANCZOS),(k%c*250,k//c*446))
        z.save('sheet.png')
    else:
        P=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(FPS),'-i','-','-c:v','libx264','-crf','17','-preset','fast','-pix_fmt','yuv420p','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-vf','scale=out_color_matrix=bt709','-movflags','+faststart',sys.argv[1]],stdin=subprocess.PIPE)
        for k in range(int(round(DUR*FPS))): P.stdin.write(frame(k/FPS).tobytes())
        P.stdin.close(); sys.exit(P.wait())
