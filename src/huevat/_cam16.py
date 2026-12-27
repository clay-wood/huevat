"""CAM16-UCS and CIEDE2000 for encoded sRGB arrays (optional; NumPy only).

Model: Li et al. (2017), "Comprehensive color solutions: CAM16, CAT16, and
CAM16-UCS", DOI 10.1002/col.22131. Viewing conditions: D65, Y_b = 20,
L_A = 64/(5 pi) cd/m2, average surround, and complete adaptation to the display
white (D = 1), which puts every R = G = B gray exactly at a' = b' = 0.
Difference formula: Sharma, Wu and Dalal (2005), DOI 10.1002/col.20070.
"""
import numpy as np

RGB_TO_XYZ = 100*np.array([[.4123907992659595, .357584339383878, .1804807884018343],
                           [.21263900587151036, .715168678767756, .07219231536073371],
                           [.01933081871559185, .11919477979462599, .9505321522496606]])
XYZ_TO_RGB = np.linalg.inv(RGB_TO_XYZ)
WHITE = RGB_TO_XYZ.sum(axis=1)
_CAT16 = np.array([[.401288, .650173, -.051461], [-.250268, 1.204414, .045854],
                   [-.002079, .048952, .953127]])
_CAT16_INVERSE = np.linalg.inv(_CAT16)
_L_A, _Y_B, _C, _N_C, _D = 64/(5*np.pi), 20., .69, 1., 1.
_K = 1/(5*_L_A+1)
_F_L = .2*_K**4*(5*_L_A)+.1*(1-_K**4)**2*(5*_L_A)**(1/3)
_N = _Y_B/WHITE[1]
_Z = 1.48+np.sqrt(_N)
_N_BB = .725*_N**-.2
_ADAPT = _D*WHITE[1]/(_CAT16@WHITE)+1-_D
_OPPONENT = np.array([[2, 1, .05], [1, -12/11, 1/11], [1/9, 1/9, -2/9]])
_FROM_OPPONENT = np.array([[460, 451, 288], [460, -891, -261], [460, -220, -6300]])/1403
_TO_RGB = XYZ_TO_RGB@_CAT16_INVERSE/_ADAPT      # cone responses, after decompression, to linear sRGB
VIEWING = {"white": "D65", "Y_b": _Y_B, "L_A": _L_A, "surround": "average", "adaptation": _D}


def linearize(rgb):
    rgb = np.asarray(rgb, dtype=float)
    return np.where(rgb <= .04045, rgb/12.92, (np.maximum(rgb+.055, 0)/1.055)**2.4)


def encode(rgb):
    return np.where(rgb <= .0031308, 12.92*rgb, 1.055*np.maximum(rgb, 1e-12)**(1/2.4)-.055)


def _compress(cone):
    x = (_F_L*np.abs(cone)/100)**.42
    return 400*np.sign(cone)*x/(x+27.13)


_WHITE_RESPONSE = _compress(_ADAPT*(_CAT16@WHITE))
_A_WHITE = (_WHITE_RESPONSE@np.array([2, 1, .05]))*_N_BB


def _eccentricity(h):
    return .25*(np.cos(h+2)+3.8)


def from_linear(rgb):
    """Linear sRGB (..., 3) to CAM16-UCS J', a', b'."""
    response = _compress((np.asarray(rgb)@RGB_TO_XYZ.T@_CAT16.T)*_ADAPT)
    p2, a, b = np.moveaxis(response@_OPPONENT.T, -1, 0)
    h = np.arctan2(b, a)
    J = 100*(np.maximum(p2*_N_BB/_A_WHITE, 0))**(_C*_Z)
    u = response@np.array([1, 1, 1.05])+.305
    t = 50000/13*_N_C*_N_BB*_eccentricity(h)*np.hypot(a, b)/u
    M = t**.9*np.sqrt(J/100)*(1.64-.29**_N)**.73*_F_L**.25
    M_ucs = np.log1p(.0228*M)/.0228
    return np.stack([1.7*J/(1+.007*J), M_ucs*np.cos(h), M_ucs*np.sin(h)], axis=-1)


def to_linear(ucs):
    """CAM16-UCS to linear sRGB without clipping; out-of-gamut stays visible."""
    return to_linear_with_slopes(ucs)[0]


def to_linear_with_slopes(ucs):
    """``to_linear``, and a function that returns d(linear)/d(J', a', b') with shape (..., 3, 3)."""
    Jp, ap, bp = np.moveaxis(np.asarray(ucs, dtype=float), -1, 0)
    J = Jp/(1.7-.007*Jp)
    M_ucs, h = np.hypot(ap, bp), np.arctan2(bp, ap)
    M = np.expm1(.0228*M_ucs)/.0228
    scale = np.sqrt(np.maximum(J, 1e-12)/100)*(1.64-.29**_N)**.73*_F_L**.25
    t = (M/scale)**(1/.9)
    p2 = _A_WHITE*(np.maximum(J, 1e-12)/100)**(1/(_C*_Z))/_N_BB
    cos, sin = np.cos(h), np.sin(h)
    p1 = 50000/13*_N_C*_N_BB*_eccentricity(h)
    # u = R+G+1.05B is itself linear in p2, a and b, so chroma has a closed form.
    divisor = 23*p1+11*t*cos+108*t*sin
    gamma = 23*(p2+.305)*t/divisor
    response = np.stack([p2, gamma*cos, gamma*sin], axis=-1)@_FROM_OPPONENT.T
    x = np.minimum(np.abs(response), 399.9)
    cone = np.sign(response)*100/_F_L*(27.13*x/(400-x))**(1/.42)
    linear = (cone/_ADAPT)@_CAT16_INVERSE.T@XYZ_TO_RGB.T

    def slopes():
        J_rate, radius = 1.7/(1.7-.007*Jp)**2/np.maximum(J, 1e-12), np.maximum(M_ucs, 1e-9)
        p2_J = p2/(_C*_Z)*J_rate
        t_J = -t/1.8*J_rate
        t_radius = t/.9*np.exp(.0228*M_ucs)/np.maximum(M, 1e-9)
        gamma_t = 23*(p2+.305)*23*p1/divisor**2
        gamma_J = gamma_t*t_J+23*t/divisor*p2_J
        gamma_radius = gamma_t*t_radius
        gamma_h = -gamma*(23*50000/13*_N_C*_N_BB*-.25*np.sin(h+2)+t*(108*cos-11*sin))/divisor
        # Along the radius gamma changes by gamma_radius; across it, gamma turns and changes with hue.
        across_a, across_b = (gamma_h*cos-gamma*sin)/radius, (gamma_h*sin+gamma*cos)/radius
        zero = np.zeros_like(p2)
        opponent = np.stack([p2_J, zero, zero,
                             gamma_J*cos, gamma_radius*cos*cos-across_a*sin, gamma_radius*cos*sin+across_a*cos,
                             gamma_J*sin, gamma_radius*sin*cos-across_b*sin, gamma_radius*sin*sin+across_b*cos],
                            axis=-1).reshape(p2.shape+(3, 3))
        slope = np.where(x < 399.9, np.abs(cone)/.42*400/np.maximum(x*(400-x), 1e-12), 0)
        return _TO_RGB@(slope[..., None]*(_FROM_OPPONENT@opponent))
    return linear, slopes


def from_srgb(rgb):
    return from_linear(linearize(rgb))


def srgb_to_lab(rgb):
    ratio = linearize(rgb)@RGB_TO_XYZ.T/WHITE
    f = np.where(ratio > 216/24389, np.cbrt(ratio), ratio*841/108+4/29)
    return np.stack([116*f[..., 1]-16, 500*(f[..., 0]-f[..., 1]), 200*(f[..., 1]-f[..., 2])], axis=-1)


def ciede2000(first, second):
    """CIEDE2000 between CIELAB arrays with unit parametric factors."""
    (L1, a1, b1), (L2, a2, b2) = np.moveaxis(np.asarray(first), -1, 0), np.moveaxis(np.asarray(second), -1, 0)
    mean = ((np.hypot(a1, b1)+np.hypot(a2, b2))/2)**7
    g = 1+.5*(1-np.sqrt(mean/(mean+25.**7)))
    C1, C2 = np.hypot(g*a1, b1), np.hypot(g*a2, b2)
    h1, h2 = np.degrees(np.arctan2(b1, g*a1)) % 360, np.degrees(np.arctan2(b2, g*a2)) % 360
    colored = C1*C2 > 0
    dh = np.where(colored, (h2-h1+180) % 360-180, 0)
    # The published convention maps an exactly opposite pair to +180.
    dh = np.where(colored & (dh == -180) & (h2 > h1), 180, dh)
    dH = 2*np.sqrt(C1*C2)*np.sin(np.radians(dh/2))
    L, C = (L1+L2)/2, (C1+C2)/2
    total = h1+h2
    h = np.where(~colored, total, np.where(np.abs(h1-h2) <= 180, total/2,
                                         np.where(total < 360, total/2+180, total/2-180)))
    T = (1-.17*np.cos(np.radians(h-30))+.24*np.cos(np.radians(2*h))
         +.32*np.cos(np.radians(3*h+6))-.2*np.cos(np.radians(4*h-63)))
    S_L = 1+.015*(L-50)**2/np.sqrt(20+(L-50)**2)
    S_C, S_H = 1+.045*C, 1+.015*C*T
    R = -2*np.sqrt(C**7/(C**7+25.**7))*np.sin(np.radians(60*np.exp(-((h-275)/25)**2)))
    c, H = (C2-C1)/S_C, dH/S_H
    return np.sqrt(((L2-L1)/S_L)**2+c**2+H**2+R*c*H)
