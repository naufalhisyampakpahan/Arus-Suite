from PIL import Image,ImageDraw
from pathlib import Path
import sys
color=sys.argv[2] if len(sys.argv)>2 else "#ffda38"
im=Image.new("RGBA",(256,256),(0,0,0,0));d=ImageDraw.Draw(im)
d.rounded_rectangle((6,6,250,250),radius=30,fill="#17212a")
d.polygon([(62,35),(222,35),(180,206),(26,206)],fill=color)
d.polygon([(42,214),(182,214),(179,222),(39,222)],fill=color)
# Angular original ARUS monogram, cutout crossbar.
d.polygon([(85,178),(122,62),(164,62),(177,178),(144,178),(141,155),(113,155),(106,178)],fill="#17212a")
d.polygon([(120,131),(138,131),(132,94)],fill=color)
im.save(Path(sys.argv[1]),format="ICO",sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])
