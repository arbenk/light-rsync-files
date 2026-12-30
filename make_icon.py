from app import QApplication,glyph
from PIL import Image
app=QApplication([])
glyph('badge',128).save('build/icon.png')
Image.open('build/icon.png').save('app.ico',sizes=[(n,n) for n in (16,20,24,32,40,48,64,128,256)])
