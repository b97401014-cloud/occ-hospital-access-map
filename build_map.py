#!/usr/bin/env python3
"""產生 19 家職業傷病診治專責醫院的 Google 我的地圖匯入檔 (KML + CSV)。
名單：勞動部 2026-11-06 新聞稿附圖；地址：行政院公報 2026-11-12 農輔字第1150246408號公告附表 編號1–19。
座標：OpenStreetMap Nominatim（院區主體位置）。"""
import csv, urllib.parse
from xml.sax.saxutils import escape
from pathlib import Path

H = [  # 區域, 簡稱, 全名, 地址, lat, lng, 備註
 ("北區","臺大醫院","國立臺灣大學醫學院附設醫院","臺北市中正區常德街1號",25.04200,121.51690,""),
 ("北區","臺北榮總","臺北榮民總醫院","臺北市北投區石牌路二段322號5樓",25.12101,121.51973,"公報登載地址為石牌路二段322號5樓；院本部為石牌路二段201號"),
 ("桃竹苗區","林口長庚","長庚醫療財團法人林口長庚紀念醫院","桃園市龜山區復興街5號",25.06079,121.36715,""),
 ("桃竹苗區","部立桃園醫院","衛生福利部桃園醫院","桃園市桃園區中山路1492號",24.97789,121.26810,""),
 ("桃竹苗區","新竹臺大分院","國立臺灣大學醫學院附設醫院新竹臺大分院新竹醫院","新竹市經國路一段442巷25號",24.81637,120.98007,""),
 ("中區","童綜合醫院","童綜合醫療社團法人童綜合醫院","臺中市梧棲區臺灣大道八段699號",24.24772,120.54307,"梧棲院區"),
 ("中區","臺中榮總","臺中榮民總醫院","臺中市西屯區臺灣大道四段1650號",24.18455,120.60476,""),
 ("中區","中國附醫","中國醫藥大學附設醫院","臺中市北區育德路2號",24.15402,120.68335,""),
 ("中區","中山附醫","中山醫學大學附設醫院","臺中市南區建國北路一段110號",24.12157,120.65014,"大慶院區"),
 ("中區","彰化基督教醫院","彰化基督教醫療財團法人彰化基督教醫院","彰化縣彰化市南校街135號",24.07153,120.54407,""),
 ("雲嘉南區","臺大雲林分院","國立臺灣大學醫學院附設醫院雲林分院","雲林縣虎尾鎮學府路95號",23.73479,120.42640,"公報登載為虎尾院區；另有斗六院區（斗六市雲林路二段579號）"),
 ("雲嘉南區","聖馬爾定醫院","天主教中華聖母修女會醫療財團法人天主教聖馬爾定醫院","嘉義市東區大雅路二段565號",23.47577,120.46745,""),
 ("雲嘉南區","成大醫院","國立成功大學醫學院附設醫院","臺南市北區勝利路138號",23.00206,120.21974,""),
 ("雲嘉南區","奇美醫院","奇美醫療財團法人奇美醫院","臺南市永康區中華路901號",23.02070,120.22130,"永康院區"),
 ("高屏區","高雄榮總","高雄榮民總醫院","高雄市左營區大中一路386號",22.67938,120.32353,""),
 ("高屏區","高醫附醫","財團法人私立高雄醫學大學附設中和紀念醫院","高雄市三民區自由一路100號",22.64638,120.30954,""),
 ("高屏區","高雄長庚","長庚醫療財團法人高雄長庚紀念醫院","高雄市鳥松區大埤路123號",22.64886,120.35490,""),
 ("高屏區","小港醫院","高雄市立小港醫院（委託財團法人私立高雄醫學大學經營）","高雄市小港區山明路482號",22.56751,120.36341,""),
 ("東區","花蓮慈濟","佛教慈濟醫療財團法人花蓮慈濟醫院","花蓮縣花蓮市中央路三段707號",23.99557,121.59238,""),
]
assert len(H) == 19
COLORS = {"北區":"ff2f8fe8","桃竹苗區":"ff50af4c","中區":"ff7a6fe6","雲嘉南區":"ffa69a26","高屏區":"ffb0279c","東區":"ff0098ff"}  # aabbggrr
def main():
    here = Path(__file__).parent
    gm = lambda name: "https://www.google.com/maps/search/?api=1&query=" + urllib.parse.quote(name)

    with open(here/"職業傷病診治專責醫院_19家.csv","w",newline="",encoding="utf-8-sig") as f:
        w = csv.writer(f); w.writerow(["編號","區域","簡稱","醫院全名","地址","緯度","經度","備註","Google地圖"])
        for i,(r,s,n,a,la,lo,m) in enumerate(H,1): w.writerow([i,r,s,n,a,la,lo,m,gm(n)])

    k = ['<?xml version="1.0" encoding="UTF-8"?>','<kml xmlns="http://www.opengis.net/kml/2.2"><Document>',
         '<name>職業傷病診治專責醫院（19家）</name>',
         '<description>勞動部認可職業傷病診治專責醫院，2026年11月名單。來源：勞動部新聞稿 2026-11-06、行政院公報 2026-11-12。</description>']
    for r,c in COLORS.items():
        k.append(f'<Style id="s_{r}"><IconStyle><color>{c}</color><scale>1.1</scale><Icon><href>https://maps.google.com/mapfiles/kml/paddle/wht-blank.png</href></Icon></IconStyle></Style>')
    for r in COLORS:
        k.append(f'<Folder><name>{r}</name>')
        for i,(rr,s,n,a,la,lo,m) in enumerate(H,1):
            if rr != r: continue
            desc = f"{n}<br>地址：{a}" + (f"<br>備註：{m}" if m else "")
            k.append(f'<Placemark><name>{escape(s)}</name><description><![CDATA[{desc}]]></description>'
                     f'<styleUrl>#s_{r}</styleUrl><ExtendedData><Data name="醫院全名"><value>{escape(n)}</value></Data>'
                     f'<Data name="地址"><value>{escape(a)}</value></Data><Data name="區域"><value>{r}</value></Data></ExtendedData>'
                     f'<Point><coordinates>{lo},{la},0</coordinates></Point></Placemark>')
        k.append('</Folder>')
    k.append('</Document></kml>')
    (here/"職業傷病診治專責醫院_19家.kml").write_text("\n".join(k),encoding="utf-8")
    print("ok", len(H))


if __name__ == "__main__":
    main()
