from clock_icons import assets
icons=assets()
import json,sys,datetime as dt,time,urllib.request,os
from pathlib import Path
sys.path.insert(0,'.clock-libs')
from lunardate import LunarDate
def read(name):return Path(name).read_text(encoding='utf-8-sig')
cities=json.loads(read('cities.json'))
weather=json.loads(read('forecast.json')) if Path('forecast.json').exists() else {}
def build():
 now=dt.datetime.now(dt.timezone(dt.timedelta(hours=8)))
 lunar={}
 for i in range(40):
  day=now.date()+dt.timedelta(days=i)
  d=LunarDate.from_solar_date(day.year,day.month,day.day)
  lunar[str(day)]=('閏' if d.isLeapMonth else '')+'正二三四五六七八九十冬臘'[d.month-1]+'月'+str(d.day)+'日'
 data=json.dumps(dict(stamp=int(now.timestamp()),lunar=lunar,places=list(cities),weather=weather),ensure_ascii=False)
 html=read('kindle.html').replace('__BOOT__',data).replace('__ICONS__',icons)
 Path('touch.new').write_text(html,encoding='utf8')
 os.replace('touch.new','touch.html')
def update():
 global weather
 coords=list(zip(*cities.values()))
 url='https://api.open-meteo.com/v1/forecast?latitude='+','.join(map(str,coords[0]))+'&longitude='+','.join(map(str,coords[1]))+'&daily=weather_code,temperature_2m_max,temperature_2m_min,rain_sum,showers_sum&timezone=Asia%2FTaipei&forecast_days=4'
 with urllib.request.urlopen(url,timeout=15) as r:data=json.load(r)
 if len(data)==len(cities):weather={name:x['daily'] for name,x in zip(cities,data)}
if __name__=='__main__':
 while True:
  try:update()
  except Exception as e:print(type(e).__name__,flush=True)
  for _ in range(60):
   build()
   if '--once' in sys.argv:sys.exit()
   time.sleep(60)
