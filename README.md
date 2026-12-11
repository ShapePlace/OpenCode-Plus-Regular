<p align="center">
  <img src="title.png" width="400" alt="OpenCode Plus Regular">
</p>

<p align="center">A minimal pixel font with Latin letters and digits.</p>

## About

OpenCode Plus is inspired by the official [OpenCode Font](https://opencode.ai/font), a six-letter typeface (`o p e n c d`) cut from the wordmark of [OpenCode](https://github.com/anomalyco/opencode). This project covers the full Latin alphabet and digits.

> This is an independent project, not affiliated with or endorsed by OpenCode or Anomaly.

## Features

- Blocky, grid-based glyphs of varying widths
- Characters: `A–Z`, `0–9` and space
- Lowercase input renders with the same glyphs as uppercase
- Available as TTF, OTF, WOFF, WOFF2, SVG and BDF

- V2 Has `A–Z`, `0-9`, almost all symbols and some emoji

> **Note:** punctuation and non-Latin scripts are not supported yet.

## Download V1

| Format | File | Best for |
| --- | --- | --- |
| TTF | [OpenCodePlus-Regular-V1.ttf](font/V1/ttf/OpenCodePlus-Regular-V1.ttf) | Desktop apps |
| OTF | [OpenCodePlus-Regular-V1.otf](font/V1/otf/OpenCodePlus-Regular-V1.otf) | Design tools |
| WOFF2 | [OpenCodePlus-Regular-V1.woff2](font/V1/woff2/OpenCodePlus-Regular-V1.woff2) | Modern browsers |
| WOFF | [OpenCodePlus-Regular-V1.woff](font/V1/woff/OpenCodePlus-Regular-V1.woff) | Older browsers |
| SVG | [OpenCodePlus-Regular-V1.svg](font/V1/svg/OpenCodePlus-Regular-V1.svg) | Legacy SVG fonts |
| BDF | [OpenCodePlus-Regular-V1.bdf](font/V1/bdf/OpenCodePlus-Regular-V1.bdf) | Bitmap and embedded use |

# Download V2

| Format | File | Best for |
| --- | --- | --- |
| TTF | [OpenCodePlus-Regular-V2.ttf](font/V2/ttf/OpenCodePlus-Regular-V2.ttf) | Desktop apps |
| OTF | [OpenCodePlus-Regular-V2.otf](font/V2/otf/OpenCodePlus-Regular-V2.otf) | Design tools |
| WOFF2 | [OpenCodePlus-Regular-V2.woff2](font/V2/woff2/OpenCodePlus-Regular-V2.woff2) | Modern browsers |
| WOFF | [OpenCodePlus-Regular-V2.woff](font/V2/woff/OpenCodePlus-Regular-V2.woff) | Older browsers |
| SVG | [OpenCodePlus-Regular-V2.svg](font/V2/svg/OpenCodePlus-Regular-V2.svg) | Legacy SVG fonts |
| BDF | [OpenCodePlus-Regular-V2.bdf](font/V2/bdf/OpenCodePlus-Regular-V2.bdf) | Bitmap and embedded use |

## Installation

Download the TTF or OTF file, then:

- **Windows:** right-click the file and select **Install**
- **macOS:** double-click the file and click **Install Font**
- **Linux:** copy the file to `~/.local/share/fonts/` and run `fc-cache -f`

## Web usage

(font/../woff2 or font/../wof — this ".." say that you can use other versions, for example V1 and V2)

Copy the `font/../woff2` and `font/../woff` folders into your project, keeping the paths:

```css
@font-face {
  font-family: "OpenCode Plus";
  src: url("font/../woff2/OpenCodePlus-Regular.woff2") format("woff2"),
       url("font/../woff/OpenCodePlus-Regular.woff") format("woff");
  font-weight: 400;
  font-style: normal;
  font-display: swap;
}

.pixel-title {
  font-family: "OpenCode Plus", monospace;
  font-size: 80px;
}
```

## Links

- [Official OpenCode Font](https://opencode.ai/font)
- [OpenCode on GitHub](https://github.com/anomalyco/opencode)

## License

Fan-made font by ShapePlace, hand-drawn pixel by pixel and based on the OpenCode logo. Licensed under the [SIL Open Font License 1.1](OFL.txt): free to use and modify, but the font may not be sold on its own. The OpenCode name, logo and official font belong to their respective owners.
