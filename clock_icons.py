from PIL import Image, ImageDraw, ImageFont, ImageOps
import base64,io,json
def encoded(im):
 buf=io.BytesIO()
 im.save(buf,format='PNG')
 return 'data:image/png;base64,'+base64.b64encode(buf.getvalue()).decode()
def assets():
 result={}
 font=ImageFont.truetype('LXGWWenKaiTC-Medium.ttf',54)
 im=Image.new('L',(384,72),255)
 ImageDraw.Draw(im).text((192,36),'大南五甲邦基師',font=font,anchor='mm',fill=0)
 result['logo']=encoded(im)
 for key in ('cloud','sun','mist','rain','temp','drop','battery'):
  im=Image.new('L',(64,64),255)
  d=ImageDraw.Draw(im)
  def line(points):d.line(points,fill=0,width=4)
  if key=='sun':
   d.ellipse((16,16,48,48),outline=0,width=4)
   for a,b in ((0,1),(1,0),(-1,0),(0,-1),(0.7,0.7),(-0.7,0.7),(0.7,-0.7),(-0.7,-0.7)):line((32+a*21,32+b*21,32+a*30,32+b*30))
  if key in ('cloud','rain'):
   for color,j in ((0,0),(255,4)):
    for x,y,r in ((17,30,14),(31,22,18),(47,30,14)):d.ellipse((x-r+j,y-r+j,x+r-j,y+r-j),fill=color)
    d.rectangle((16,25,48,44-j),fill=color)
   if key=='rain':
    for x in (17,34,51):line((x,49,x-5,60))
  if key=='mist':
   for i in range(4):line((4+(i%2)*8,12+i*13,51+(i%2)*8,12+i*13))
  if key=='temp':
   d.rounded_rectangle((24,3,40,48),radius=8,outline=0,width=5)
   d.ellipse((18,32,46,60),fill=255,outline=0,width=5)
   line((32,19,32,48));d.ellipse((26,40,38,52),fill=0)
  if key=='drop':
   d.ellipse((11,18,53,60),fill=0);d.polygon([(32,1),(13,30),(51,30)],fill=0)
   d.arc((19,22,48,51),90,170,fill=255,width=4)
  if key=='battery':
   d.rectangle((1,15,55,49),outline=0,width=5);d.rectangle((56,24,63,40),fill=0)
  # Forecast icons let the background of today's column show through.
  if key!='battery':im=Image.merge('LA',(Image.new('L',im.size,0),ImageOps.invert(im)))
  result[key]=encoded(im)
 return json.dumps(result)
