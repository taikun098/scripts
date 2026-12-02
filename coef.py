import math
SR=16000
def coeffs(fc,Q,high):
    w0=2*math.pi*fc/SR; c=math.cos(w0); s=math.sin(w0); al=s/(2*Q)
    a0=1+al
    if high:
        b0=(1+c)/2/a0; b1=-(1+c)/a0; b2=(1+c)/2/a0
    else:
        b0=(1-c)/2/a0; b1=(1-c)/a0; b2=(1-c)/2/a0
    a1=-2*c/a0; a2=(1-al)/a0
    return (b0,b1,b2,a1,a2)
print('HP', ['%.4f'%v for v in coeffs(110,0.7071,True)])
print('LP', ['%.4f'%v for v in coeffs(3800,0.7071,False)])
