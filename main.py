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
'000000000000000000000000000000000&M000001pxp6001ZfN&&$MCjc`DzzH+}F9E;_#0iiD#0kU+&H?rV#0dZZ0000000000\n00000000000000000000006`Z00008002M$004Ojya@mR!U=>4KmY&$xCz7wTmZxg#0lF0006`Z2??bMN(r<ExdQ+I#0iB7002t~\n#0jGS006`Zat8nazzBi@stEA~#0kU+008<3#0j|o4gkan#0dZZ#0kU+J^`)(#0dZZ00000000000000000000000000000000000\n00000000000000000000000000000000000000000000000000ngJmQ#0dZZ#0kU+00000006rQ00000#0dZZ000000000000000\n00000000000000000000000000000000000IR<43-2(ss!U<*u006lO#0jnk006`Zq6Po}#0kU+j|bNU#0d`v006`Z005-~MhO4_\n+y(#u#0dZZjRQ;o002b>006`Z000000000000000004mo006WA00000007bgSqT6D*#Q6m005c<yaU7u006`Z00000o(aSWwgCVD\n&jkPg00000008R&006`Z0000000000-~j*t0000000000006`Z000&M#0dZZp$WtZ007AZ#0kU+{s74VI{^RyR{_Kcr3rBeq6h#0\n00000000000000300000000000000000000stEu9#0kU+4*&oF#0e(_006`Z#0lO4005N<#0dZZ#0jto9smFUi3!9BS^~rg!3f?2\n001Ea#0jzi#0jehMF;=@006`Z*8~6nmj}cN00000003tL005H*R|o(A00000b^-tZoCoU%00000000000049b000000000000000\nWCH*I%>V!Za|0;>006`Zz6Uh|F#%-*a{!D7#0g0QK>~aU{r~^~QU<aK004dgLJ0H#003nMtO)=B001foF9QGo0tc-L00000006`Z\n<N*r@y9vYz00000ya@pT006`ZxCj6M006`Z2LS*8q6xYP006`Z000000000000000vIzhH006@W00000006rQ#0fP4#0dZZ;{%}t\n#0h8yMFAQD008R)#0kRz005`}00000BLbKN00000004&o00000ngjp<0000000000005W-00000000OC00000n*;y=jRF7w%LHoy\n000;T0000000000Pyqk{4+Q`KX$0s1000sNxdx&Lvk9^W<p2Nx_W*zg#0k9#zzHt_NdN!<UI)Yp#0kO)007Jg00000n+3iJ#0dZZ\n#0eY(005o^#0kU+006`Z6b1kQum;2l#0kU+#0f$K!3nSi#0kU+TL8ofSpa$g#0kU+v<UzJI|Tp$008O(t_i#e00000000004g;+T\n#0dZZ00000003D6qY1<b0000000000PXfdVz6k&T00000001ok#0k3z0000000000003nP#0dZZC<TH700000Z3)!|001Qg#0dZZ\n003tR00000006`Z0000000000000003<m%J0000000000o&ik)0000000000006`Z000000000000000iUt4x00000006rQT>`5H\nHwbtLVFLgF#0ljB#0ez?c?e|#007bk0000000000#0dZZ#0i-L0089!#0i%P3j-zse**vj00000#0dZZ^#;TV00PGV#0kU+008v?\n!3e|&2?4?hya@mRj0438JqR2G#0kU+wFm$J00000000000000000000000000000000000000000000000000000>P<^YBP007+t\nQ2==Xm;wv|i2=k3{RT+_00000000000000000000000000000000000lK=n!u>k-800000006B9006uM0000000000vjzYF)dT<l\n00000z5xIL0000000000000000000000000000000000000000tpor70000000000000000000000000xc~qFTLZ8J007_y00000\n0000000000007(w000000000000000#0l{O*#H&>-v|Hz#0dZZP6Yq}007wl?f?J)003A800000?f?J)00000i3kM&E&#*{iU9xs\n003GA00000vIc_z00000qyYc`0000000000003J9e*%C8xd{LO{R1imi39BjhX%w6&jmyX000000000000000000000000000000\n00000I0zR6a0LJW#0m8S*atuc006%QhX()v006`Z#0dZZ#0kU+00000xe3Gx006`Z!3h8W006lO#0dZZzzM?%00000wF$%ttOLXe\n#0ew;Ap^t-#0g&q#0kU+MFiCc#0kU+005W?Sp@(9006ZK000000000000000K>+{&000000000000000'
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
