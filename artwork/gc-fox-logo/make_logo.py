"""Draws the gc-fox logo files. Run from this folder: python make_logo.py

512 canvas, symmetric shapes are given as their left half. The proportions of the head come from
a photo of a real fox. The letters are drawn as strokes, so no font licence is involved.
"""
O, R, W, K, G = "#E9752B", "#B4511B", "#FFF5E8", "#1E2430", "#2F7556"
def sym(start, *segs):
    d = f"M{start[0]} {start[1]}"
    p = start
    back = []
    for s in segs:
        if len(s) == 2:
            d += f"L{s[0]} {s[1]}"
            back.append((p,))
        else:
            d += "C" + " ".join(map(str, s))
            back.append((s[2:4], s[0:2], p))
        p = s[-2:]

    def mirror(q):
        return f"{512 - q[0]} {q[1]}"

    d += "L" + mirror(p)
    for b in reversed(back):
        d += ("L" if len(b) == 1 else "C") + " ".join(mirror(q) for q in b)
    return d + "Z"


def both(s): return s+f'<g transform="matrix(-1 0 0 1 512 0)">{s}</g>'
P=lambda d,f,x="":f'<path d="{d}" fill="{f}" {x}/>'
def svg(b,bg=None,vb="0 0 512 512",r=112):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}">'+(f'<rect width="512" height="512" rx="{r}" fill="{bg}"/>' if bg else "")+b+'</svg>'

# head
HEAD=sym((256,172),(246,172,234,173,224,176),(206,126,168,62,134,48),(112,40,101,58,100,86),(97,140,102,184,115,222),(108,262,118,302,138,336),(158,376,180,412,206,442),(222,460,240,466,256,466))
CHEEK=sym((256,398),(240,396,222,390,213,374),(198,336,162,304,113,284),(116,304,126,316,138,336),(158,376,180,412,206,442),(222,460,240,466,256,466))
def doorstep(o=O,w=W,k=K,eyes=True,ear=None,cheek=None,line=None):
    s=P(HEAD,o)+P(CHEEK,cheek or w,f'stroke="{line or cheek or w}" stroke-width="{10 if line else 3}" stroke-linejoin="round"')
    s+=both(P("M130 82C122 122 124 172 140 212C158 214 184 204 200 190C186 146 160 102 130 82Z",w)+P("M130 82C122 122 124 172 140 212C150 214 158 212 166 209C170 160 154 112 130 82Z",ear or k))
    s+=P("M220 408C220 394 238 390 256 390C274 390 292 394 292 408C292 426 274 440 256 440C238 440 220 426 220 408Z",k)
    if eyes:
        s+=both(f'<circle cx="194" cy="300" r="23" fill="{k}"/>')+f'<circle cx="202" cy="292" r="7" fill="{w}"/><circle cx="326" cy="292" r="7" fill="{w}"/>'
    return s
def place(b,s=1,x=0,y=0,rot=0): return f'<g transform="translate({x} {y}) rotate({rot} 256 256) translate({256*(1-s)} {256*(1-s)}) scale({s})">{b}</g>'

def cachebox(w=W,box=G,lid="#24604A"):
    return (f'<rect x="48" y="368" width="416" height="46" rx="16" fill="{lid}"/>'+P("M70 414H442L430 488C428 500 420 506 408 506H104C92 506 84 500 82 488Z",box)
      +P("M256 496C240 474 228 462 228 446A28 28 0 0 1 284 446C284 462 272 474 256 496Z",w)+f'<circle cx="256" cy="446" r="10" fill="{box}"/>')
def paws(o,k):
    return both(P("M84 376C84 346 104 334 126 334C148 334 168 346 168 376C168 394 156 400 126 400C96 400 84 394 84 376Z",o)+f'<path d="M114 380V396M138 380V396" stroke="{k}" stroke-width="7" stroke-linecap="round"/>')
# fox looks out of the cache box
def peek(o=O,w=W,k=K,box=G,lid="#24604A",paw=None):
    return place(doorstep(o,w,k),.9,0,-72)+cachebox(w,box,lid)+paws(paw or k,w)

# headfirst into the cache
def dig(o=O,w=W,k=K,box=G,lid="#24604A",pin=W):
    s=P("M270 214C300 220 352 216 372 176C392 134 372 84 404 34C440 66 464 120 450 176C434 242 372 284 300 276Z",o)
    s+=P("M404 34C440 66 464 112 452 164C436 150 426 164 414 146C404 158 394 142 380 146C382 106 380 72 404 34Z",w)
    s+=f'<path d="M190 256C172 222 176 196 152 168M262 244C250 210 256 184 238 150" stroke="{o}" stroke-width="46" stroke-linecap="round" fill="none"/>'
    s+=P("M176 190L142 206C118 190 104 168 106 146C108 128 128 122 142 134C160 150 170 168 176 190Z",k)+P("M262 176L224 184C206 162 198 138 206 118C214 102 234 102 244 116C256 134 262 154 262 176Z",k)
    s+=P("M150 380C132 284 180 206 256 204C332 202 372 276 354 380Z",o)
    s+=f'<rect x="84" y="356" width="336" height="44" rx="15" fill="{lid}"/>'+P("M102 400H402L390 474C388 486 380 492 368 492H136C124 492 116 486 114 474Z",box)
    s+=P("M252 484C238 464 227 453 227 438A25 25 0 0 1 277 438C277 453 266 464 252 484Z",pin)+f'<circle cx="252" cy="438" r="9" fill="{box}"/>'
    return s

# own letters, drawn as strokes: no font licence involved
WB="0 0 700 226"
def word(c=K,a=O,sw=27):
    st=f'fill="none" stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round"'
    return (f'<g {st} stroke="{c}"><circle cx="64" cy="110" r="48"/><path d="M112 62V166C112 196 92 212 64 212C46 212 32 206 22 196"/>'
      f'<path d="M256 78A48 48 0 1 0 256 142"/><path d="M436 26C404 18 388 34 388 62V158M356 66H428"/><circle cx="510" cy="110" r="48"/></g>'
      f'<g {st} stroke="{a}"><path d="M298 110H326"/><path d="M604 64L678 156M678 64L604 156"/></g>')


def lock(mark, letters, accent, vb):
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 250">'
      f'<svg width="220" height="250" viewBox="{vb}">{mark}</svg><g transform="translate(246 24)">{word(letters,accent)}</g></svg>')

HV = "90 30 332 450"
disc = f'<circle cx="256" cy="256" r="256" fill="{K}"/>' + place(doorstep("#fff","#fff",K,line=K), .94)
FILES = {
    "icon": svg(place(doorstep(), .94, 0, 2), G),
    "icon-small": svg(place(doorstep(), 1.06, 0, 2), G, r=96),
    "logo-light": lock(doorstep(cheek="#F8DCBD"), K, O, HV),
    "logo-dark": lock(doorstep(), W, O, HV),
    "logo-one-colour": lock(disc, K, K, "0 0 512 512"),
    "fox-in-box": svg(peek(), None, "40 -10 432 524"),
    "fox-headfirst": svg(dig(), None, "76 20 388 480"),
    # black paws would vanish on a dark page
    "fox-in-box-dark": svg(peek(paw=R), None, "40 -10 432 524"),
    "fox-headfirst-dark": svg(dig(k=R), None, "76 20 388 480"),
}
if __name__ == "__main__":
    for name, content in FILES.items():
        with open(name + ".svg", "w", encoding="utf-8", newline="\n") as f:
            f.write(content + "\n")
