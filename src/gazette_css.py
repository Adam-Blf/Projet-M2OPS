"""Feuille de style de La gazette, direction « Brief » validee par Adam le 01/12/2026.

Titres en Anybody (variable, largeur et graisse), texte en Literata. Les deux fichiers sont
servis a cote des pages (`fonts/`), jamais depuis un CDN. Une couleur par rubrique, contraste
AA mesure : texte blanc sur la pastille en clair (5,3:1 au moins), texte sombre sur la
pastille en sombre (7,4:1 au moins).
"""

RUBRIQUE_CLASSE = {
    "Politique": "politique", "International": "international", "Économie": "economie",
    "Société": "societe", "Justice": "justice", "Sport": "sport", "Culture": "culture",
    "Faits divers": "faits-divers",
}

CSS = """
@font-face{font-family:"Anybody";src:url(fonts/anybody.woff2) format("woff2");
font-weight:100 900;font-stretch:50% 150%;font-display:swap}
@font-face{font-family:"Literata";src:url(fonts/literata.woff2) format("woff2");
font-weight:200 900;font-display:swap}
:root{--fond:#f6f3ec;--carte:#fff;--encre:#141414;--doux:#5b5850;--trait:#e3ded3;
--sur-pastille:#fff;--politique:#2f3fc4;--international:#0b6e77;--economie:#9a4a06;
--societe:#8e2f63;--justice:#4a4e69;--sport:#16733a;--culture:#b03a12;--faits-divers:#b3261e;
--titre:"Anybody","Arial Narrow",sans-serif;--texte:"Literata",Georgia,serif;
color-scheme:light dark}
@media (prefers-color-scheme:dark){:root{--fond:#111214;--carte:#1c1d21;--encre:#eeebe4;
--doux:#a8a49b;--trait:#2c2d33;--sur-pastille:#111214;--politique:#9aa6ff;
--international:#5cc8d2;--economie:#f0a35e;--societe:#f08cc0;--justice:#b7bbd6;
--sport:#6fd39a;--culture:#ff9b73;--faits-divers:#ff8a80}}
*{box-sizing:border-box}
body{margin:0;background:var(--fond);color:var(--encre);font:17px/1.6 var(--texte)}
main{max-width:68rem;margin:0 auto;padding:2rem 1rem 4rem}
a{color:inherit;text-underline-offset:3px;text-decoration-thickness:1px}
a:hover,a:focus-visible{text-decoration-thickness:2px}
:focus-visible{outline:3px solid var(--politique);outline-offset:2px}
.une{display:flex;flex-wrap:wrap;align-items:end;justify-content:space-between;gap:.5rem 2rem;
border-bottom:6px solid var(--encre);padding-bottom:1rem}
h1{font:900 clamp(3rem,11vw,6.5rem)/.85 var(--titre);font-stretch:62%;margin:0;
text-transform:uppercase;letter-spacing:-.01em}
.date{font:700 1rem/1.2 var(--titre);font-stretch:90%;text-transform:uppercase;
letter-spacing:.06em}
.chiffres{display:flex;flex-wrap:wrap;gap:.4rem 1.6rem;margin:1rem 0 0;padding:0;list-style:none;
color:var(--doux);font:600 .95rem/1.3 var(--titre)}
.chiffres b{color:var(--encre);font-size:1.6rem;font-stretch:75%;margin-right:.3rem}
nav ul{display:flex;flex-wrap:wrap;gap:.5rem;margin:1.2rem 0 0;padding:0;list-style:none}
.pastille{display:inline-block;background:var(--c,var(--encre));color:var(--sur-pastille);
font:800 .72rem/1 var(--titre);font-stretch:110%;text-transform:uppercase;letter-spacing:.08em;
padding:.45rem .65rem;border-radius:99px;text-decoration:none}
nav a.pastille:hover{transform:translateY(-1px)}
section{margin-top:2.6rem;scroll-margin-top:1rem}
h2{font:900 2rem/1 var(--titre);font-stretch:70%;text-transform:uppercase;margin:0 0 1rem;
display:flex;align-items:center;gap:.7rem}
h2::before{content:"";width:.9rem;height:.9rem;border-radius:50%;background:var(--c)}
.grille{display:grid;gap:1rem;grid-template-columns:repeat(auto-fill,minmax(19rem,1fr))}
article{background:var(--carte);border:1px solid var(--trait);border-top:5px solid var(--c);
border-radius:14px;padding:1.1rem 1.2rem 1rem;display:flex;flex-direction:column;gap:.55rem;
transition:transform .2s ease,box-shadow .2s ease}
article:hover{transform:translateY(-2px);box-shadow:0 10px 24px -14px rgba(0,0,0,.35)}
.grille article:first-child{grid-column:1/-1}
.grille article:first-child h3{font-size:clamp(1.5rem,3.2vw,2.1rem)}
.tete{display:flex;justify-content:space-between;align-items:center;gap:.5rem}
.medias{font:800 .85rem/1 var(--titre);color:var(--doux);white-space:nowrap}
.medias b{font-size:1.5rem;color:var(--encre);font-stretch:75%;margin-right:.2rem}
h3{font:800 1.3rem/1.15 var(--titre);font-stretch:85%;margin:0}
.resume{margin:0}.src{color:var(--doux);font-size:.82rem}
.portee{margin:0;color:var(--doux);font:600 .85rem/1.3 var(--titre)}
details{border-top:1px solid var(--trait);padding-top:.5rem;margin-top:auto}
summary{cursor:pointer;font:800 .85rem/1.4 var(--titre);text-transform:uppercase;
letter-spacing:.05em}
details ul{margin:.5rem 0 0;padding-left:1.1rem}details li{margin:.35rem 0;font-size:.95rem}
.bref{background:var(--encre);color:var(--fond);border-radius:14px;padding:1.4rem 1.4rem 1.2rem}
.bref h2::before{background:var(--faits-divers)}
.bref ol{margin:0;padding:0;list-style:none;display:grid;gap:.2rem 2rem;
grid-template-columns:repeat(auto-fill,minmax(20rem,1fr));counter-reset:b}
.bref li{counter-increment:b;display:flex;gap:.7rem;padding:.6rem 0;
border-bottom:1px solid color-mix(in srgb,var(--fond) 20%,transparent)}
.bref li::before{content:counter(b,decimal-leading-zero);font:900 1.1rem/1.4 var(--titre);
opacity:.6}
.bref .src{color:inherit;opacity:.75}
footer{margin-top:3rem;border-top:1px solid var(--trait);padding-top:1rem;color:var(--doux);
font-size:.85rem}
.archives{list-style:none;padding:0;display:grid;gap:.5rem;
grid-template-columns:repeat(auto-fill,minmax(16rem,1fr))}
.archives a{display:block;background:var(--carte);border:1px solid var(--trait);border-radius:10px;
padding:.8rem 1rem;font:700 1rem var(--titre);text-decoration:none}
@media (prefers-reduced-motion:no-preference){
section{animation:monte .5s ease both}
@keyframes monte{from{opacity:0;transform:translateY(12px)}to{opacity:1;transform:none}}}
@media (prefers-reduced-motion:reduce){article,nav a.pastille{transition:none}
article:hover{transform:none}}
"""
