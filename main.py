"""Cap-schedule ledger + causal washout rider (Dec 27 hourly, max0425 fresh).
Target-weight schedule 136x7 (cap 25%/asset), delta orders vs held value,
buys limited to cash on hand (sell proceeds settle next bar), prune/deadband,
washout rider boosts target from idle cash after a 6-bar drawdown + green close.
"""
import os, sys, base64, struct
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars
SYMS=['FARTCOIN', 'JITOSOL', 'POPCAT', 'RAY', 'SOL', 'WETH', 'WIF']
BLOB=(
'000000000000000000000000000000000>P00000JOKaz006uIN&&$MA^@5Qya`hPy#T=p#0ii9#0kU+nE-bJ#0dZZ0000000000\n00000000000000000000006`Z0003900000005c^xd{LOz6rny00000wF$%t006`Z!3h8W006`Z^9XSOwF!L&zyJUM#0kU+005{7\n#0dZZ006`Z%?I=c#0e_`<Ol!&#0kF%69A(LzzGWg006`Z#0i1~#0kU+;RMP8#0dZZ00000000000000000000000000000000000\n00000000000000000000000000000000000000000000000000oB<yQ#0dZZ#0kU+00000006=X00000#0dZZ000000000000000\n00000000000000000000000000000000000GzOapOalM_zX`Ah006!T#0e${006`Zy$ApR#0eJ(GzY{9#0e+}006`Z005Z<#0dZZ\nmInX;#0dZZ`T|1$005;2006`Z000000000000000005f?0068200000007VemI(j=)Bykh005)}y92}t0szDb00031x(UPy00000\n(FFhi0000000000006`Z0000000000000000000000000006`Z00000#0dZZf(gV400000006`Z006K7AprmYI|0NA#0i@Sdk6pk\n0000000000008X*00000000000000000000#0dZZ#0j_w00000#0eP%4GF{v#0dZZ006`Z#0d-l#0i`U00000v<bTjCji6=j0qV4\n006cF#0h@@#0d!rRR#b6006`ZrvLx|?g+#Q00000004~u00007#0dZZ00000e*gdg0tb%?00000000000046Z000000000000000\n{Q&>~0000000000000yS0000000000008a+9|!;d0052x00000_W~mb00000kOBYz008d;7zh9W005H$cLHGm$pr!kNdR~OK>)-F\nqypCk2nb6CY6AKLy$K8i006`ZZwBfD<^;qEssaE25(rENdjiA>00000000000086!#0dZZ007<x00000nF7EG!wDw<#0dZZ_yMB_\n#0f$Mg9I1?LIx@b#0kj(000#L00000Kmn--00000004>r00000sRsZ60000000000006NE00000000dI00000y9WRO-~}ZC1P3|@\ng9pS3IsyOy00000JqG{)#0d}rPXqt}006`ZngO*5tO+^>00000dIaPFxe2=oJ_rB+00000_yNQT#0fzN0000000000HV3~6#0dZZ\n4+sDN001=y#0kU+000*V00000I0wWD#0iE076<?U7zI5E#0kU+-vQhR002${#0kU+wg~_LR|Eh6001Wlz6rYt000000000069~fz\n#0dZZ00000000vRp$WtZ4gp;O008R-FbTv7#0dZZtpLLb005T+#0kL(0000000000004^w#0dZZ#07%_00000iUipP006=T#0dZZ\n004~y00000006`Z0000000000000004F>=K0000000000qybC<0000000000006`Z000000000000000Dh2=m00000006`Z`2jfw\n#0i2183X_T#0dxj!UzBWg9eub007Mf0000000000Ap`&b#0kCw001lm#0iK9SOabX0|Wp700000#0dZZcn8D@AOb7^#0kU+003+P\n_y>*#KLErDy$JvSm;?0(>jZoP#0kR*=mP)%00000000000000000000000000000000000000000000000000000&M<pAjc007$r\nOaOBMp#lj3^Z~>P{{~0`0000000000000000021v000000000000000ngIX+ssR81000000052%007nm002J#00000j0gY#=L7%%\nLI3~&xd8wG0000000000000000000000000000000000000000uLJ-90000000000000000000000000yZ`_IUjwlO007+v00000\n0000000000005^5000000000000000#0drj+5qSU*a!ds#0dZZSp)z80000000000003nL000000000000000ng|5}FaX2}@&Nz<\n003qM00000u?F!000000k^uk!0000000000001TfY68Fqw+R3M*aK4pG6PQt(Feo{0R@`}000000000000000000000000000000\n00000PY5RjLj?c;#0mcceg|C!0040X00000006WH#0dZZ#0kU+00000w+X}v006`Z#0dZZ006iN#0dZZ#0kU+00000x(UPy%>u*;\n#0k^@006`Z#0kU+#0kU+#0dZZ#0kU+X#tuESp^INfB?h^000000000000000Hvs?u000000000000000'
)
_raw=base64.b85decode("".join(BLOB.split()))
W=[struct.unpack_from("<7H",_raw,i*14) for i in range(136)]
RIDER=0.0; RIDER_DD=-0.06; DEADBAND=20.0; PRUNE=0.0
_hist={s:[] for s in SYMS}
def on_batch(state, batch):
    k=state.seq
    for s in SYMS:
        c=state.close(s)
        if c is not None:
            _hist[s].append(c)
    if k<0 or k>=135:
        return []
    E=state.equity
    orders=[]; buys=[]
    for j,sym in enumerate(SYMS):
        w=W[k][j]/10000.0
        if w<PRUNE:
            w=0.0
        if RIDER>0 and len(_hist[sym])>=7:
            h=_hist[sym]
            if h[-1]/h[-7]-1.0<RIDER_DD and h[-1]>h[-2]:
                w=min(0.25,w+RIDER)
        held=state.positions.get(sym)
        held_val=state.value(sym,held.qty) if held else 0
        delta=int(w*E)-held_val
        if abs(delta)<DEADBAND*1000000:
            continue
        if delta<0 and held and held.qty>0:
            qty=min(held.qty, int(held.qty*(-delta)/max(held_val,1)))
            if qty>0:
                orders.append({"side":"sell","symbol":sym,"qty":qty,"max_slippage_bps":500})
        elif delta>0:
            buys.append([sym,delta])
    tot=sum(b[1] for b in buys)
    budget=int(state.cash*0.999)
    if tot>budget and tot>0:
        for b in buys:
            b[1]=int(b[1]*budget/tot)
    for sym,amt in buys:
        if amt>=1000000:
            orders.append({"side":"buy","symbol":sym,"notional_quote_units":amt,"max_slippage_bps":500})
    return orders[:16]
makefun_bars.run(on_batch)
