import sys
from PIL import Image
a=[Image.open(p) for p in sys.argv[3:]]; n=int(sys.argv[2]); w,h=a[0].size; f=Image.new('RGB',(w*n,h*-(-len(a)//n)))
for i,x in enumerate(a): f.paste(x,(i%n*w,i//n*h))
f.save(sys.argv[1])
