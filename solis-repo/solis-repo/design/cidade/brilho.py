"""o halo da lente em volta das lâmpadas: python brilho.py entrada saida [força]"""
import sys,numpy as np; from PIL import Image
a=np.asarray(Image.open(sys.argv[1]).convert('RGB')).astype('f')/255; k=float(sys.argv[3]) if len(sys.argv)>3 else .5; h,w,_=a.shape; l=a**2.2; b=np.clip(l-.72,0,1)/.28*l; o=l.copy()
fy,fx=np.fft.fftfreq(2*h)[:,None],np.fft.rfftfreq(2*w)[None]                 # o dobro do tamanho, pra o halo não dar a volta na borda
for r,p in ((.004,.45),(.012,.35),(.035,.22)):
    G=np.exp(-2*np.pi**2*(r*w)**2*(fx**2+fy**2)); g=np.stack([np.fft.irfft2(np.fft.rfft2(b[:,:,i],(2*h,2*w))*G,(2*h,2*w))[:h,:w] for i in range(3)],2); o=1-(1-np.clip(o,0,1))*(1-np.clip(g*p*k*3,0,1))
Image.fromarray((np.clip(o,0,1)**(1/2.2)*255+.5).astype('uint8')).save(sys.argv[2],quality=95)
