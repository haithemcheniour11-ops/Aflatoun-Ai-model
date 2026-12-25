import React from "react";
import {
  AbsoluteFill,
  Img,
  interpolate,
  spring,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";

export type GenericShotProps = {
  shotId: string;
  stage: string;
  title: string;
  caption: string;
  onScreenText: string[];
  cameraMove: string;
  designNotes: string;
  assetDataUrl: string;
};

export const defaultShotProps: GenericShotProps = {
  shotId: "sample",
  stage: "generic",
  title: "A story takes shape.",
  caption: "A reusable vertical motion-graphics scene.",
  onScreenText: ["A story takes shape."],
  cameraMove: "none",
  designNotes: "Original procedural graphics; no external media.",
  assetDataUrl: "",
};

const accents: Record<string, string> = {
  topic: "#ff876d",
  research: "#69d9c2",
  storyboard: "#92a7ff",
  visuals: "#ffc96e",
  voice: "#f58ac8",
  render: "#6dc8ff",
  review: "#a9e77c",
  insights: "#c39cff",
  endcard: "#69d9c2",
  generic: "#69d9c2",
};

const labelFor = (stage: string): string =>
  stage.replace(/-/g, " ").toUpperCase();

const tilcayoShotIds = new Set([
  "known-by-name",
  "local-name",
  "clue-not-proof",
  "type-locality",
  "genome-comparison",
  "tilcayo-branch",
  "not-first-sighting",
  "open-questions",
  "better-map-of-life",
]);

const paperTextureSvg =
  '<svg xmlns="http://www.w3.org/2000/svg" width="160" height="160"><filter id="grain"><feTurbulence type="fractalNoise" baseFrequency=".42" numOctaves="3" seed="13" stitchTiles="stitch"/><feColorMatrix type="saturate" values="0"/><feComponentTransfer><feFuncA type="table" tableValues="0 .34"/></feComponentTransfer></filter><rect width="100%" height="100%" filter="url(#grain)"/></svg>';
const paperTexture = `url("data:image/svg+xml,${encodeURIComponent(paperTextureSvg)}")`;

const CatSilhouette: React.FC<{
  x: number;
  y: number;
  scale: number;
  fill: string;
}> = ({ x, y, scale, fill }) => (
  <g transform={`translate(${x} ${y}) scale(${scale})`}>
    <path
      d="M36 76C46 52 75 44 104 49c14 2 24 8 31 19l14-3c8-2 16 1 19 8l-10 9-17-2c-5 13-18 20-35 22l-3 22h-12l-4-21H66l-5 21H48l2-25C37 94 31 86 36 76Z"
      fill={fill}
    />
    <path
      d="m133 68-5-29 19 17 15-22 2 31M38 76C17 72 14 54 24 46c8-6 17-2 20 5"
      fill="none"
      stroke={fill}
      strokeLinecap="round"
      strokeLinejoin="round"
      strokeWidth="9"
    />
    <circle cx="153" cy="69" r="2.5" fill="#f4efe3" />
  </g>
);

const Visual: React.FC<{
  shotId: string;
  stage: string;
  frame: number;
  accent: string;
}> = ({
  shotId,
  stage,
  frame,
  accent,
}) => {
  const pulse = 1 + Math.sin(frame / 9) * 0.035;
  const reveal = Math.min(1, frame / 24);
  if (shotId === "known-by-name") {
    return (
      <svg width="500" height="390" viewBox="0 0 500 390" fill="none">
        <path d="M36 344V147m35 197V98m390 246V122m-38 222V174" stroke="#638171" strokeWidth="12" strokeLinecap="round" />
        <path d="m34 192 48-43m-46 92 44-35m368-23 48-43m-48 96 45-36" stroke="#638171" strokeWidth="8" strokeLinecap="round" />
        <path d="M108 342c25-92 72-118 117-127m-109 127c37-54 72-65 110-69m152 69c-19-87-58-119-102-139m98 139c-29-55-60-72-96-80" stroke="#a8bba7" strokeWidth="4" strokeLinecap="round" />
        <CatSilhouette x={126 + Math.sin(frame / 12) * 5} y={145} scale={1.45} fill="#14283d" />
        <circle cx="387" cy="104" r={37 * pulse} stroke={accent} strokeWidth="4" />
        <text x="387" y="123" fill={accent} fontFamily="Arial, sans-serif" fontSize="58" fontWeight="700" textAnchor="middle">?</text>
        <path d={`M91 347H409`} stroke={accent} strokeOpacity={reveal} strokeWidth="3" strokeDasharray="8 12" />
      </svg>
    );
  }
  if (shotId === "local-name") {
    return (
      <svg width="500" height="390" viewBox="0 0 500 390" fill="none">
        <rect x="62" y="42" width="376" height="306" rx="24" fill="#fffdf7" stroke={accent} strokeWidth="3" />
        <path d="M94 110H405M94 282H405" stroke="#d8d4c9" strokeWidth="2" />
        <path d="m91 257 72-65 54 40 63-89 45 48 78-68" stroke="#638171" strokeWidth="4" strokeLinecap="round" strokeLinejoin="round" />
        <text x="96" y="157" fill="#14283d" fontFamily="Arial, sans-serif" fontSize="37" fontWeight="700" letterSpacing="3">TILCAYO</text>
        <text x="98" y="185" fill={accent} fontFamily="Arial, sans-serif" fontSize="14" fontWeight="700" letterSpacing="2">A NAME FROM THE YUNGAS</text>
        <CatSilhouette x={300} y={205 + Math.sin(frame / 14) * 3} scale={0.58} fill="#14283d" />
        <path d="M83 77h37m260 0h37" stroke={accent} strokeWidth="4" strokeLinecap="round" />
      </svg>
    );
  }
  if (shotId === "clue-not-proof") {
    return (
      <svg width="500" height="390" viewBox="0 0 500 390" fill="none">
        <rect x="34" y="62" width="190" height="262" rx="24" fill="#fffdf7" stroke="#14283d" strokeWidth="3" />
        <rect x="276" y="62" width="190" height="262" rx="24" fill="#fffdf7" stroke={accent} strokeWidth="3" />
        <CatSilhouette x={45} y={119} scale={0.84} fill="#14283d" />
        <CatSilhouette x={286} y={119} scale={0.84} fill="#14283d" />
        {[0, 1, 2, 3].map((spot) => (
          <circle key={spot} cx={spot % 2 ? 339 : 365} cy={spot < 2 ? 181 : 196} r="4" fill="#f27664" opacity=".85" />
        ))}
        <circle cx={241 + Math.sin(frame / 10) * 9} cy="151" r="43" stroke={accent} strokeWidth="5" />
        <path d={`m271 ${181 + Math.sin(frame / 10) * 9} 32 34`} stroke={accent} strokeWidth="7" strokeLinecap="round" />
        <text x="129" y="285" fill="#14283d" fontFamily="Arial, sans-serif" fontSize="15" fontWeight="700" letterSpacing="2" textAnchor="middle">FIELD CLUE</text>
        <text x="371" y="285" fill={accent} fontFamily="Arial, sans-serif" fontSize="15" fontWeight="700" letterSpacing="2" textAnchor="middle">NOT PROOF</text>
      </svg>
    );
  }
  if (shotId === "type-locality") {
    return (
      <svg width="500" height="390" viewBox="0 0 500 390" fill="none">
        <path d="m269 38 47 15 22 34 34 14 11 38-19 30 8 35-25 30-6 47-31 43-23-26-11-44-26-31 4-37-19-34 10-40-12-34 20-25Z" fill="#fffdf7" stroke="#14283d" strokeWidth="4" strokeLinejoin="round" />
        <path d="m267 107 35-9 23 20-8 30-32 8-20-20Z" fill="#159b8e" fillOpacity=".72" stroke="#159b8e" strokeWidth="3" />
        <circle cx="303" cy="126" r={10 * pulse} fill="#f27664" stroke="#fffdf7" strokeWidth="4" />
        <path d="M303 139v72h-90" stroke={accent} strokeWidth="3" strokeDasharray="7 8" />
        <rect x="45" y="220" width="226" height="104" rx="20" fill="#fffdf7" stroke="#14283d" strokeWidth="2" />
        <text x="68" y="258" fill={accent} fontFamily="Arial, sans-serif" fontSize="16" fontWeight="700" letterSpacing="2">BOLIVIA · LA PAZ</text>
        <text x="68" y="292" fill="#14283d" fontFamily="Arial, sans-serif" fontSize="21" fontWeight="700">NOR YUNGAS</text>
        <text x="68" y="313" fill="#647887" fontFamily="Arial, sans-serif" fontSize="13" letterSpacing="1">SCHEMATIC · NOT A RANGE</text>
      </svg>
    );
  }
  if (shotId === "genome-comparison") {
    return (
      <svg width="500" height="390" viewBox="0 0 500 390" fill="none">
        {Array.from({ length: 38 }, (_, index) => (
          <circle
            key={`reveal-${index}`}
            cx={61 + (index % 10) * 39}
            cy={61 + Math.floor(index / 10) * 25}
            r={index < 8 ? 8 : 6}
            fill={index < 8 ? "#f27664" : "#159b8e"}
            opacity={
              (index < 8 ? 1 : 0.72) *
              Math.max(0, Math.min(1, (frame - index * 1.1) / 5))
            }
          />
        ))}
        <path d={`M250 172v48m0 0-154 76m154-76-78 76m78-76v76m0-76 78 76m-78-76 154 76`} stroke="#14283d" strokeWidth="4" strokeLinecap="round" strokeDasharray="8 10" strokeDashoffset={Math.max(0, 70 - frame * 2)} />
        {[96, 172, 250, 328, 404].map((x, index) => (
          <circle key={x} cx={x} cy="296" r={index === 2 ? 14 : 10} fill={index === 2 ? "#f27664" : "#159b8e"} />
        ))}
        <path d="M92 335H408" stroke="#a7b4b5" strokeWidth="3" />
        <text x="250" y="363" fill="#14283d" fontFamily="Arial, sans-serif" fontSize="15" fontWeight="700" letterSpacing="2" textAnchor="middle">38 GENOMES · 8 MUSEUM SAMPLES</text>
      </svg>
    );
  }
  if (shotId === "tilcayo-branch") {
    return (
      <svg width="500" height="390" viewBox="0 0 500 390" fill="none">
        <path d="M250 322V253m0 0-135-91m135 91-66-104m66 104v-133m0 133 66-104m-66 104 135-91" stroke="#14283d" strokeWidth="5" strokeLinecap="round" />
        <path d="M250 322V253l-66-104" stroke="#f27664" strokeWidth="7" strokeLinecap="round" />
        {[115, 184, 250, 316, 385].map((x, index) => (
          <circle key={x} cx={x} cy={index === 0 || index === 4 ? 162 : index === 1 || index === 3 ? 149 : 120} r={index === 1 ? 14 : 9} fill={index === 1 ? "#f27664" : "#159b8e"} />
        ))}
        <path d="M86 344H414" stroke="#a7b4b5" strokeWidth="3" strokeLinecap="round" />
        <path d={`M103 344H${103 + Math.min(285, frame * 8)}`} stroke="#f27664" strokeWidth="5" strokeLinecap="round" />
        <text x="250" y="76" fill="#14283d" fontFamily="Arial, sans-serif" fontSize="26" fontStyle="italic" fontWeight="700" textAnchor="middle">Leopardus tilcayo</text>
        <text x="250" y="106" fill={accent} fontFamily="Arial, sans-serif" fontSize="15" fontWeight="700" letterSpacing="2" textAnchor="middle">ESTIMATED LINEAGE SPLIT</text>
      </svg>
    );
  }
  if (shotId === "not-first-sighting") {
    return (
      <svg width="500" height="390" viewBox="0 0 500 390" fill="none">
        <rect x="32" y="64" width="197" height="258" rx="24" fill="#fffdf7" stroke="#14283d" strokeWidth="3" />
        <rect x="271" y="64" width="197" height="258" rx="24" fill="#fffdf7" stroke={accent} strokeWidth="3" />
        <CatSilhouette x={52} y={122} scale={0.8} fill="#14283d" />
        <text x="129" y="264" fill="#14283d" fontFamily="Arial, sans-serif" fontSize="20" fontWeight="700" letterSpacing="2" textAnchor="middle">TILCAYO</text>
        <text x="129" y="291" fill={accent} fontFamily="Arial, sans-serif" fontSize="13" fontWeight="700" letterSpacing="1" textAnchor="middle">KNOWN LOCALLY</text>
        <path d="M317 129c53 34 53 72 0 106m48-106c-53 34-53 72 0 106M317 141h48m-48 28h48m-48 28h48m-48 28h48" stroke="#159b8e" strokeWidth="4" strokeLinecap="round" />
        <circle cx="341" cy="182" r="74" stroke="#a7b4b5" strokeWidth="2" />
        <text x="369" y="291" fill="#14283d" fontFamily="Arial, sans-serif" fontSize="13" fontWeight="700" letterSpacing="1" textAnchor="middle">GENETIC EVIDENCE</text>
        <path d="M229 192H271" stroke={accent} strokeWidth="4" strokeDasharray="7 8" />
        <circle cx="250" cy="192" r="8" fill={accent} />
      </svg>
    );
  }
  if (shotId === "open-questions") {
    return (
      <svg width="500" height="390" viewBox="0 0 500 390" fill="none">
        {["FULL RANGE?", "WILD POPULATION?", "HABITAT NEEDS?"].map((label, index) => {
          const y = 66 + index * 101;
          return (
            <g key={label}>
              <rect x="52" y={y} width="396" height="76" rx="18" fill="#fffdf7" stroke="#14283d" strokeWidth="2" />
              <circle cx="91" cy={y + 38} r="18" stroke={accent} strokeWidth="3" />
              <path d={`M${83 + Math.sin(frame / 12 + index) * 2} ${y + 38}h16`} stroke={accent} strokeWidth="3" strokeLinecap="round" />
              <text x="126" y={y + 46} fill="#14283d" fontFamily="Arial, sans-serif" fontSize="19" fontWeight="700" letterSpacing="1">{label}</text>
            </g>
          );
        })}
      </svg>
    );
  }
  if (shotId === "better-map-of-life") {
    return (
      <svg width="500" height="390" viewBox="0 0 500 390" fill="none">
        <path d="M250 354V257m0 0-124-77m124 77-70-96m70 96v-117m0 117 69-96m-69 96 124-77" stroke="#14283d" strokeWidth="7" strokeLinecap="round" />
        <path d="M250 354V257l-70-96" stroke="#f27664" strokeWidth="9" strokeLinecap="round" />
        <circle cx="180" cy="161" r={13 * pulse} fill="#f27664" />
        <CatSilhouette x={149} y={31 + Math.sin(frame / 14) * 3} scale={0.86} fill="#14283d" />
        <path d="M67 355H433" stroke="#a7b4b5" strokeWidth="3" strokeLinecap="round" />
        <circle cx="126" cy="355" r="7" fill="#159b8e" />
        <circle cx="250" cy="355" r="10" fill="#f27664" />
        <circle cx="374" cy="355" r="7" fill="#159b8e" />
      </svg>
    );
  }
  if (stage === "research") {
    return (
      <svg width="500" height="390" viewBox="0 0 500 390" fill="none">
        <rect x="62" y="46" width="376" height="116" rx="24" fill="#172a3d" stroke={accent} strokeWidth="3" />
        <rect x="96" y="79" width="185" height="13" rx="6" fill="#f4f7ff" opacity=".9" />
        <rect x="96" y="108" width="276" height="10" rx="5" fill="#94a9be" />
        <circle cx="387" cy="104" r="21" fill={accent} />
        <path d="m378 104 7 7 13-16" stroke="#102033" strokeWidth="5" strokeLinecap="round" strokeLinejoin="round" />
        <rect x="92" y="210" width="316" height="124" rx="24" fill="#172a3d" stroke="#354b62" strokeWidth="3" />
        <rect x="122" y="244" width="152" height="12" rx="6" fill="#f4f7ff" opacity=".82" />
        <rect x="122" y="272" width="228" height="10" rx="5" fill="#94a9be" />
        <circle cx="375" cy="268" r="10" fill={accent} opacity=".85" />
      </svg>
    );
  }
  if (stage === "storyboard") {
    return (
      <svg width="500" height="390" viewBox="0 0 500 390" fill="none">
        <path d="M78 304H420" stroke="#40556c" strokeWidth="5" strokeLinecap="round" />
        {[0, 1, 2].map((item) => {
          const x = 92 + item * 132;
          const y = 72 + (item === 1 ? 42 : 0);
          return (
            <g key={item} transform={`translate(${x} ${y})`}>
              <rect width="106" height="152" rx="19" fill="#1b2d42" stroke={item === 1 ? accent : "#40556c"} strokeWidth="3" />
              <rect x="17" y="21" width="72" height="66" rx="12" fill={accent} opacity={0.12 + item * 0.08} />
              <circle cx={53 + Math.sin(frame / 8 + item) * 9} cy="54" r="17" fill={accent} opacity=".85" />
              <rect x="18" y="105" width="68" height="8" rx="4" fill="#d9e3ef" />
              <rect x="18" y="123" width="45" height="7" rx="4" fill="#71869b" />
            </g>
          );
        })}
        <circle cx="93" cy="304" r="12" fill={accent} />
        <circle cx="225" cy="304" r="12" fill={accent} opacity=".72" />
        <circle cx="357" cy="304" r="12" fill={accent} opacity=".48" />
      </svg>
    );
  }
  if (stage === "voice") {
    return (
      <svg width="500" height="390" viewBox="0 0 500 390" fill="none">
        <circle cx="250" cy="185" r={112 * pulse} stroke={accent} strokeOpacity=".18" strokeWidth="3" />
        <circle cx="250" cy="185" r="77" fill="#1c2e43" stroke={accent} strokeWidth="3" />
        <path d="M222 188v-19a28 28 0 0 1 56 0v19a28 28 0 0 1-56 0Z" fill={accent} />
        <path d="M210 184v7a40 40 0 0 0 80 0v-7M250 231v25m-27 0h54" stroke="#f4f7ff" strokeWidth="7" strokeLinecap="round" />
        {Array.from({ length: 17 }, (_, index) => {
          const height = 22 + Math.abs(Math.sin(frame / 6 + index * 0.65)) * 75;
          return (
            <rect
              key={index}
              x={66 + index * 23}
              y={323 - height / 2}
              width="9"
              height={height}
              rx="4"
              fill={accent}
              opacity={0.35 + (index % 4) * 0.15}
            />
          );
        })}
      </svg>
    );
  }
  if (stage === "render") {
    return (
      <svg width="500" height="390" viewBox="0 0 500 390" fill="none">
        <rect x="117" y="35" width="266" height="320" rx="30" fill="#172a3d" stroke={accent} strokeWidth="4" />
        <rect x="141" y="60" width="218" height="265" rx="20" fill="#0e1b2b" />
        <circle cx="250" cy="167" r="58" fill="#1c3045" stroke={accent} strokeWidth="3" />
        <path d="m239 138 45 29-45 29v-58Z" fill={accent} />
        <rect x="169" y="250" width="162" height="9" rx="4" fill="#40556c" />
        <rect x="169" y="250" width={Math.min(162, 42 + (frame % 100) * 1.2)} height="9" rx="4" fill={accent} />
        <path d="M97 78h-31v44m368-44h31v44M97 312h-31v-44m368 44h31v-44" stroke="#f4f7ff" strokeOpacity=".65" strokeWidth="4" strokeLinecap="round" />
      </svg>
    );
  }
  if (stage === "review") {
    return (
      <svg width="500" height="390" viewBox="0 0 500 390" fill="none">
        <rect x="84" y="52" width="332" height="280" rx="30" fill="#172a3d" stroke={accent} strokeWidth="3" />
        <circle cx="250" cy="150" r="49" fill="#253a4f" />
        <path d="M178 272c8-47 35-72 72-72s64 25 72 72" stroke="#b8c8d8" strokeWidth="14" strokeLinecap="round" />
        <circle cx="365" cy="276" r="47" fill={accent} />
        <path d="m344 276 15 15 29-34" stroke="#132239" strokeWidth="8" strokeLinecap="round" strokeLinejoin="round" />
        <path d={`M250 83v-18m0 170v-18m-85-67h-18m206 0h-18`} stroke="#f4f7ff" strokeOpacity=".65" strokeWidth="4" strokeLinecap="round" />
      </svg>
    );
  }
  if (stage === "insights") {
    return (
      <svg width="500" height="390" viewBox="0 0 500 390" fill="none">
        <rect x="62" y="49" width="376" height="286" rx="28" fill="#172a3d" stroke="#40556c" strokeWidth="3" />
        <path d="M111 275h283M111 222h283M111 169h283M111 116h283" stroke="#40556c" strokeWidth="2" strokeDasharray="7 9" />
        <path d="M111 286 173 245l57 14 65-78 48 22 51-70" stroke={accent} strokeWidth="7" strokeLinecap="round" strokeLinejoin="round" />
        <circle cx="394" cy="133" r="11" fill={accent} />
        <rect x="111" y="304" width="65" height="9" rx="4" fill="#dce6f1" opacity=".55" />
        <rect x="191" y="304" width="65" height="9" rx="4" fill="#dce6f1" opacity=".35" />
        <rect x="271" y="304" width="65" height="9" rx="4" fill="#dce6f1" opacity=".2" />
      </svg>
    );
  }
  if (stage === "visuals") {
    return (
      <svg width="500" height="390" viewBox="0 0 500 390" fill="none">
        <circle cx="245" cy="185" r={89 * pulse} fill={accent} fillOpacity=".12" stroke={accent} strokeWidth="3" />
        <rect x="95" y="99" width="108" height="108" rx="26" fill="#6dc8ff" fillOpacity=".78" transform={`rotate(-14 149 153)`} />
        <circle cx="315" cy="150" r="57" fill="#f58ac8" fillOpacity=".82" />
        <path d="m244 224 56 96H188l56-96Z" fill="#a9e77c" fillOpacity=".9" />
        <circle cx="389" cy="270" r="11" fill={accent} />
        <circle cx="112" cy="279" r="7" fill="#f4f7ff" opacity=".75" />
        <path d="M119 57h63m136 0h63" stroke="#f4f7ff" strokeOpacity=".45" strokeWidth="4" strokeLinecap="round" />
      </svg>
    );
  }
  if (stage === "topic") {
    return (
      <svg width="500" height="390" viewBox="0 0 500 390" fill="none">
        <circle cx="250" cy="190" r={114 * pulse} stroke={accent} strokeOpacity=".25" strokeWidth="3" />
        <circle cx="250" cy="190" r="78" fill="#1c3045" stroke={accent} strokeWidth="4" />
        <path d="M226 190h48m-24-24v48" stroke="#f4f7ff" strokeWidth="10" strokeLinecap="round" />
        <circle cx="121" cy="112" r="12" fill="#6dc8ff" />
        <circle cx="376" cy="121" r="10" fill="#f58ac8" />
        <circle cx="130" cy="278" r="8" fill="#a9e77c" />
        <circle cx="366" cy="281" r="14" fill="#ffc96e" />
        <path d="m144 124 45 33m124-32 42-14m-208 145 49-42m138 38-48-38" stroke="#40556c" strokeWidth="4" strokeDasharray="8 10" />
      </svg>
    );
  }
  if (stage === "endcard") {
    return (
      <svg width="500" height="390" viewBox="0 0 500 390" fill="none">
        <circle cx="250" cy="181" r="111" stroke={accent} strokeWidth="3" strokeOpacity=".45" />
        <path d="M171 225V137l79 46 79-46v88" stroke={accent} strokeWidth="16" strokeLinecap="round" strokeLinejoin="round" />
        <circle cx="250" cy="183" r="13" fill="#f4f7ff" />
        <path d="M91 320h318" stroke="#40556c" strokeWidth="3" strokeLinecap="round" />
        <circle cx="130" cy="320" r="8" fill={accent} />
        <circle cx="250" cy="320" r="8" fill={accent} opacity=".72" />
        <circle cx="370" cy="320" r="8" fill={accent} opacity=".44" />
      </svg>
    );
  }
  return (
    <svg width="500" height="390" viewBox="0 0 500 390" fill="none">
      <rect x="95" y="68" width="310" height="252" rx="34" fill="#172a3d" stroke={accent} strokeWidth="3" />
      <circle cx="250" cy="166" r={62 * pulse} fill={accent} fillOpacity=".2" stroke={accent} strokeWidth="3" />
      <path d="M220 166h60m-30-30v60" stroke="#f4f7ff" strokeWidth="7" strokeLinecap="round" />
      <rect x="147" y="256" width="206" height="10" rx="5" fill="#dce6f1" opacity=".55" />
      <rect x="176" y="279" width="148" height="8" rx="4" fill="#71869b" />
    </svg>
  );
};

export const GenericShot: React.FC<GenericShotProps> = ({
  shotId,
  stage,
  title,
  caption,
  onScreenText,
  cameraMove,
  assetDataUrl,
}) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames, width, height } = useVideoConfig();
  const portrait = height > width;
  const enter = spring({ frame, fps, config: { damping: 18, stiffness: 110 } });
  const fadeOut = interpolate(
    frame,
    [Math.max(0, durationInFrames - 12), durationInFrames - 1],
    [1, 0.78],
    { extrapolateLeft: "clamp", extrapolateRight: "clamp" },
  );
  const opacity = Math.min(enter, fadeOut);
  const isTilcayoShot = tilcayoShotIds.has(shotId);
  const accent = isTilcayoShot
    ? shotId === "known-by-name" || shotId === "better-map-of-life"
      ? "#f27664"
      : "#159b8e"
    : accents[stage] ?? accents.generic;
  const drift = interpolate(frame, [0, Math.max(1, durationInFrames)], [18, -18]);
  const cameraProgress = interpolate(
    frame,
    [0, Math.max(1, durationInFrames - 1)],
    [0, 1],
    { extrapolateLeft: "clamp", extrapolateRight: "clamp" },
  );
  const cameraEase = cameraProgress * cameraProgress * (3 - 2 * cameraProgress);
  let cameraScale = 1;
  let cameraX = 0;
  let cameraY = 0;
  if (cameraMove === "fast-zoom") {
    cameraScale = 0.88 + 0.22 * Math.min(1, frame / 12);
  } else if (cameraMove === "slow-zoom-in") {
    cameraScale = 1 + cameraEase * 0.14;
  } else if (cameraMove === "quick-slide") {
    cameraX = interpolate(frame, [0, 12], [110, 0], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
    });
  } else if (cameraMove === "move-up") {
    cameraY = interpolate(frame, [0, durationInFrames], [36, -26], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
    });
  } else if (cameraMove === "move-right") {
    cameraX = interpolate(frame, [0, durationInFrames], [-45, 45], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
    });
  } else if (cameraMove === "zoom-out") {
    cameraScale = 1.18 - cameraEase * 0.16;
  } else if (cameraMove === "move-left") {
    cameraX = interpolate(frame, [0, durationInFrames], [45, -45], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
    });
  }
  const captionWords = caption.trim().split(/\s+/).filter(Boolean);
  const visibleWordCount = Math.ceil(
    captionWords.length * Math.min(1, cameraProgress / 0.62),
  );
  const visibleCaption = isTilcayoShot
    ? captionWords.slice(0, visibleWordCount).join(" ")
    : caption;

  return (
    <AbsoluteFill
      style={{
        alignItems: "center",
        background: isTilcayoShot
          ? "#f4efe3"
          : "radial-gradient(ellipse at 50% 43%, #1a2e44 0%, #101d2e 47%, #0a1320 100%)",
        color: isTilcayoShot ? "#14283d" : "#f5f7fb",
        fontFamily: "Arial, sans-serif",
        justifyContent: "center",
        overflow: "hidden",
      }}
    >
      {isTilcayoShot ? (
        <div
          style={{
            backgroundImage: paperTexture,
            backgroundRepeat: "repeat",
            backgroundSize: "160px 160px",
            inset: 0,
            mixBlendMode: "multiply",
            opacity: 0.24,
            pointerEvents: "none",
            position: "absolute",
          }}
        />
      ) : null}
      <div
        style={{
          border: `2px solid ${isTilcayoShot ? "#159b8e22" : `${accent}55`}`,
          borderRadius: "50%",
          height: portrait ? 720 : 540,
          left: portrait ? -310 + drift : -180 + drift,
          position: "absolute",
          top: portrait ? 325 : 120,
          width: portrait ? 720 : 540,
          opacity: isTilcayoShot ? 0.7 : 1,
        }}
      />
      <div
        style={{
          border: `1px solid ${isTilcayoShot ? "#14283d18" : "#4b6075"}`,
          borderRadius: "50%",
          height: portrait ? 1030 : 700,
          position: "absolute",
          right: portrait ? -600 - drift : -220 - drift,
          top: portrait ? 590 : 300,
          width: portrait ? 1030 : 700,
          opacity: isTilcayoShot ? 0.25 : 0.35,
        }}
      />
      <div
        style={{
          alignItems: "center",
          display: "flex",
          justifyContent: "space-between",
          left: isTilcayoShot ? (portrait ? 62 : 80) : portrait ? 74 : 80,
          position: "absolute",
          right: isTilcayoShot ? (portrait ? 62 : 80) : portrait ? 74 : 80,
          top: isTilcayoShot ? (portrait ? 44 : 28) : portrait ? 95 : 48,
        }}
      >
        <div
          style={{
            color: isTilcayoShot ? "#14283d" : "#d8e2ec",
            fontSize: portrait ? 25 : 20,
            fontWeight: 700,
            letterSpacing: 5,
          }}
        >
          REPLAY
        </div>
        <div
          style={{
            border: `1px solid ${accent}88`,
            borderRadius: 40,
            color: accent,
            fontSize: 20,
            fontWeight: 700,
            letterSpacing: 2,
            padding: isTilcayoShot ? "9px 15px" : "13px 20px",
          }}
        >
          {labelFor(stage)}
        </div>
      </div>
      <div
        style={{
          alignItems: "center",
          display: "flex",
          flexDirection: "column",
          opacity,
          position: "absolute",
          left: isTilcayoShot ? 0 : portrait ? 0 : 80,
          top: isTilcayoShot ? (portrait ? 420 : 210) : portrait ? 285 : 150,
          transform: isTilcayoShot
            ? `translate(${cameraX}px, ${cameraY + (1 - enter) * 26}px) scale(${(portrait ? 1.72 : 1.52) * cameraScale})`
            : `translateY(${(1 - enter) * (portrait ? 36 : 22)}px) scale(${portrait ? 1 : 1.2})`,
          transformOrigin: "center center",
          width: isTilcayoShot ? "100%" : portrait ? "100%" : 640,
        }}
      >
        {assetDataUrl ? (
          <Img
            src={assetDataUrl}
            style={{
              border: `3px solid ${accent}`,
              borderRadius: 28,
              height: 350,
              marginBottom: 20,
              objectFit: "cover",
              width: 520,
            }}
          />
        ) : (
          <Visual shotId={shotId} stage={stage} frame={frame} accent={accent} />
        )}
      </div>
      <div
        style={{
          left: isTilcayoShot ? (portrait ? 66 : 120) : portrait ? 78 : 850,
          position: "absolute",
          right: isTilcayoShot ? (portrait ? 66 : 120) : portrait ? 78 : 90,
          textAlign: isTilcayoShot ? "center" : portrait ? "center" : "left",
          top: isTilcayoShot ? (portrait ? 132 : 55) : portrait ? 1000 : 250,
        }}
      >
        <div
          style={{
            color: accent,
            display: isTilcayoShot ? "none" : "block",
            fontSize: portrait ? 21 : 17,
            fontWeight: 700,
            letterSpacing: portrait ? 7 : 5,
            marginBottom: 28,
            textTransform: "uppercase",
          }}
        >
          {shotId.replace(/-/g, " ")}
        </div>
        <div
          style={{
            color: isTilcayoShot ? "#14283d" : undefined,
            fontSize: isTilcayoShot ? (portrait ? 64 : 62) : portrait ? 80 : 72,
            fontWeight: 800,
            letterSpacing: isTilcayoShot ? 1 : -2,
            lineHeight: isTilcayoShot ? 0.98 : 1.05,
            margin: "0 auto",
            maxWidth: isTilcayoShot ? 1660 : portrait ? 920 : 980,
            textShadow: isTilcayoShot ? "none" : "0 10px 38px #0008",
          }}
        >
          {title}
        </div>
      </div>
      {!isTilcayoShot && onScreenText.length > 1 ? (
        <div
          style={{
            display: "flex",
            flexWrap: "wrap",
            gap: 12,
            justifyContent: portrait ? "center" : "flex-start",
            left: portrait ? 100 : 850,
            position: "absolute",
            right: portrait ? 100 : 90,
            top: portrait ? 1320 : 505,
          }}
        >
          {onScreenText.slice(1).map((text) => (
            <span
              key={text}
              style={{
                backgroundColor: "#0b1420e8",
                border: `1px solid ${accent}88`,
                borderRadius: 40,
                color: accent,
                fontSize: portrait ? 19 : 17,
                fontWeight: 700,
                letterSpacing: 1,
                lineHeight: 1.2,
                padding: "10px 15px",
                textAlign: "center",
              }}
            >
              {text}
            </span>
          ))}
        </div>
      ) : null}
      {caption ? (
        <div
          style={{
            backgroundColor: isTilcayoShot ? "transparent" : "#0b1420e8",
            border: isTilcayoShot ? "none" : "1px solid #60748a",
            borderRadius: isTilcayoShot ? 0 : 22,
            bottom: isTilcayoShot ? (portrait ? 174 : 76) : portrait ? 250 : 68,
            color: isTilcayoShot ? "#14283d" : "#f5f7fb",
            fontSize: isTilcayoShot ? (portrait ? 36 : 32) : portrait ? 38 : 28,
            fontWeight: 700,
            left: isTilcayoShot ? (portrait ? 86 : 150) : portrait ? 72 : 100,
            lineHeight: 1.24,
            minHeight: isTilcayoShot ? 46 : undefined,
            padding: isTilcayoShot ? 0 : "22px 28px",
            position: "absolute",
            right: isTilcayoShot ? (portrait ? 86 : 150) : portrait ? 72 : 100,
            textAlign: "center",
          }}
        >
          {visibleCaption}
        </div>
      ) : null}
      {isTilcayoShot ? (
        <div
          style={{
            backgroundColor: accent,
            borderRadius: 6,
            bottom: portrait ? 146 : 55,
            height: 5,
            left: "50%",
            transform: `translateX(-50%) scaleX(${cameraProgress})`,
            transformOrigin: "left center",
            width: portrait ? 180 : 140,
          }}
        />
      ) : null}
      <div
        style={{
          bottom: isTilcayoShot ? (portrait ? 64 : 18) : portrait ? 105 : 22,
          color: isTilcayoShot ? "#647887" : "#94a9be",
          fontSize: portrait ? 19 : 14,
          fontWeight: 700,
          letterSpacing: portrait ? 4 : 3,
          position: "absolute",
        }}
      >
        {isTilcayoShot ? "ORIGINAL MOTION GRAPHICS · HUMAN REVIEW" : "LOCAL BY DESIGN · HUMAN REVIEW"}
      </div>
    </AbsoluteFill>
  );
};
