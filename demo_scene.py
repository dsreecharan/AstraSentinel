"""Deterministic synthetic scene shared by demo feed and demo inference."""
from PIL import Image, ImageDraw
from integrated_feed import WIDTH, HEIGHT


def scene(sequence):
    im=Image.new('RGB',(WIDTH,HEIGHT),'#adc4d0')
    d=ImageDraw.Draw(im)
    d.rectangle((0,300,WIDTH,HEIGHT),fill='#657078')
    d.rectangle((70,90,400,340),fill='#d0c7ad')
    for x in (100,205,310):
        d.rectangle((x,130,x+58,210),fill='#61798a')
    for x in (970,1120):
        d.rectangle((x,170,x+18,365),fill='#705a41')
        d.ellipse((x-65,70,x+85,220),fill='#52764e')
    for x in range(0,WIDTH,140):
        d.rectangle((x,575,x+75,582),fill='#e6dfb4')
    x=(sequence*5)%850+30
    d.polygon([(x,470),(x+48,400),(x+195,400),(x+250,465),(x+290,485),
               (x+290,540),(x,540)],fill='#4278a6')
    d.polygon([(x+55,465),(x+72,410),(x+180,410),(x+228,465)],fill='#c5dbe4')
    for offset in (52,232):
        d.ellipse((x+offset-28,510,x+offset+28,566),fill='#22282d')
    # Fixed fictional plate on the generated vehicle; never derived from a camera.
    d.rectangle((x+98,484,x+210,511),fill='white',outline='black',width=2)
    d.text((x+104,491),'DEMO 1234',fill='black')
    d.text((20,18),'SYNTHETIC DEMO - NOT DRONE FOOTAGE',fill='black')
    return im

