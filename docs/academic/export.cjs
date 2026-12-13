/* Render the checked-in academic sources. Run from the repository root. */
const fs = require('node:fs');
const path = require('node:path');
const { execFileSync } = require('node:child_process');
const { chromium } = require('playwright');
const PptxGenJS = require('pptxgenjs');

const academic = 'docs/academic';
const work = fs.mkdtempSync(path.join(require('node:os').tmpdir(), 'mtech-export-'));
const exportsDir = path.join(academic, 'exports');
const branch = 'https://github.com/amarpal-Apk/predictive-autoscaling-cloud-native/blob/fix/final-audit-closure/';
const palette = { ink: '112538', muted: '465C70', accent: '176D62', rule: 'CFDFDE', paper: 'F7FAF9' };

async function diagrams(browser) {
  const page = await browser.newPage({ deviceScaleFactor: 2 });
  await page.setContent('<style>body{margin:0;background:white}#diagram{width:max-content}svg{max-width:none!important}</style><div id="diagram"></div>');
  const bundle = path.join(path.dirname(require.resolve('mermaid/package.json')), 'dist/mermaid.min.js');
  await page.addScriptTag({ content: fs.readFileSync(bundle, 'utf8') });
  for (const name of fs.readdirSync(path.join(academic, 'diagrams')).filter(name => name.endsWith('.mmd'))) {
    const source = fs.readFileSync(path.join(academic, 'diagrams', name), 'utf8');
    await page.evaluate(async diagram => {
      mermaid.initialize({ startOnLoad: false, theme: 'neutral', flowchart: { htmlLabels: false, useMaxWidth: false } });
      await mermaid.parse(diagram);
      const output = await mermaid.render('diagram-source', diagram);
      document.querySelector('#diagram').innerHTML = output.svg;
    }, source);
    await page.locator('#diagram svg').screenshot({ path: path.join(work, name.replace(/\.mmd$/, '.png')) });
    console.log('Parsed and rendered', name);
  }
  await page.close();
}

function readSlides() {
  const outline = fs.readFileSync(path.join(academic, 'PRESENTATION_OUTLINE.md'), 'utf8');
  return outline.split(/^## /m).slice(1).map(section => {
    const [heading] = section.split('\n');
    const title = heading.replace(/^\d+\. /, '');
    const time = section.match(/^\*\*Time:\*\* (.+)$/m)[1];
    const bullets = [...section.matchAll(/^- (.+)$/gm)].map(match => match[1]);
    const notes = section.match(/^\*\*Presenter notes:\*\* (.+)$/m)[1];
    const visual = section.match(/^\*\*Visual:\*\* \[([^\]]+)\]\(([^)]+)\)/m);
    let figure;
    if (visual && visual[2].endsWith('.mmd')) figure = path.join(work, path.basename(visual[2], '.mmd') + '.png');
    if (visual && visual[2].endsWith('.png')) figure = path.join(academic, visual[2]);
    return { title, time, bullets, notes, figure, caption: visual?.[1] };
  });
}

async function deck() {
  const pptx = new PptxGenJS();
  pptx.layout = 'LAYOUT_WIDE';
  pptx.title = 'Predictive Autoscaling for Microservices Using Machine Learning';
  pptx.subject = 'M.Tech final-year project';
  const slides = readSlides();
  slides.forEach(({ title, time, bullets, notes, figure, caption }, index) => {
    const slide = pptx.addSlide();
    slide.background = { color: palette.paper };
    slide.addShape(pptx.ShapeType.rect, { x: 0, y: 0, w: 13.333, h: 0.11, fill: { color: palette.accent }, line: { color: palette.accent } });
    const cover = index === 0;
    slide.addText(title, { x: .65, y: cover ? 1.23 : .45, w: cover ? 11.5 : 12, h: cover ? 1.95 : .95,
      margin: 0, fontFace: 'Aptos Display', fontSize: cover ? 39 : 29, color: palette.ink, bold: true, valign: 'mid' });
    const column = figure ? 4.15 : 11.75;
    const bulletStart = cover ? 3.57 : 1.73;
    bullets.forEach((bullet, line) => {
      slide.addShape(pptx.ShapeType.rect, { x: .7, y: bulletStart + line * .82 + .16, w: .075, h: .29,
        line: { color: palette.accent }, fill: { color: palette.accent } });
      slide.addText(bullet.replace(' | ', ', '), { x: .91, y: bulletStart + line * .82, w: column - .22,
        h: .72, margin: 0, fontFace: 'Aptos', fontSize: figure ? 18 : 23, color: palette.ink, valign: 'mid' });
    });
    if (figure) {
      slide.addShape(pptx.ShapeType.rect, { x: 5.1, y: 1.55, w: 7.55, h: 4.98, fill: { color: 'FFFFFF' }, line: { color: palette.rule } });
      const png = fs.readFileSync(figure);
      const pixelsWide = png.readUInt32BE(16);
      const pixelsHigh = png.readUInt32BE(20);
      const scale = Math.min(7.28 / pixelsWide, 4.34 / pixelsHigh);
      const w = pixelsWide * scale;
      const h = pixelsHigh * scale;
      slide.addImage({ path: figure, x: 5.23 + (7.28 - w) / 2,
        y: 1.7 + (4.34 - h) / 2, w, h, altText: caption });
      slide.addText(caption, { x: 5.25, y: 6.13, w: 7.15, h: .23, margin: 0, fontSize: 11, color: palette.muted });
    }
    slide.addShape(pptx.ShapeType.line, { x: .65, y: 6.91, w: 12, h: 0, line: { color: palette.rule } });
    slide.addText('M.Tech project   /   ' + time, { x: .65, y: 7.01, w: 9, h: .23, margin: 0, fontSize: 10, color: palette.muted });
    slide.addText(String(index + 1).padStart(2, '0') + ' / ' + slides.length, { x: 11.4, y: 7.01, w: 1.25, h: .23, margin: 0, align: 'right', fontSize: 10, color: palette.muted });
    slide.addNotes(notes);
  });
  await pptx.writeFile({ fileName: path.join(exportsDir, 'Faculty_Presentation.pptx') });
}

async function report(browser) {
  let source = fs.readFileSync(path.join(academic, 'FINAL_PROJECT_REPORT.md'), 'utf8');
  source = source.replace(/(!?)\[([^\]]+)\]\(([^)]+)\)/g, (whole, image, label, target) => {
    if (/^(https?:|#)/.test(target)) return whole;
    const resolved = path.normalize(path.join(academic, target));
    return image ? '![' + label + '](' + resolved + ')'
      : '[' + label + '](' + branch + resolved + ')';
  });
  source += '\n\n### C. Editable system diagrams\n\n';
  const captions = ['High-level system', 'Request and metrics flow', 'Model pipeline', 'Scaling decision', 'Mode ownership', 'Kubernetes deployment', 'Matched experimental workflow'];
  fs.readdirSync(path.join(academic, 'diagrams')).filter(name => name.endsWith('.mmd')).sort().forEach((file, index) => {
    source += '![' + 'Figure ' + (index + 2) + '. ' + captions[index] + '.](' + path.join(work, file.replace(/\.mmd$/, '.png')) + ')\n\n';
  });
  const html = execFileSync('pandoc', ['-f', 'markdown', '-t', 'html5', '--standalone', '--embed-resources',
    '--metadata', 'pagetitle=Predictive Autoscaling for Microservices Using Machine Learning'],
    { input: source, encoding: 'utf8', maxBuffer: 12 * 1024 * 1024 });
  const css = `@page{size:A4;margin:18mm 17mm 19mm}body{font:11pt/1.48 "Liberation Sans",sans-serif;color:#172c40;max-width:none;margin:0;padding:0}h1{font-size:28pt;line-height:1.12;color:#104f4b;margin-top:15mm}h2{font-size:17pt;color:#104f4b;border-bottom:1px solid #ccdcd9;padding-bottom:4pt;margin-top:20pt}h3{font-size:13pt}a{color:#176d62}h1,h2,h3{break-after:avoid}p{orphans:3;widows:3}table{font-size:9.3pt;width:100%;break-inside:avoid}thead{background:#e6f1ee}td,th{padding:5pt}figure{border:1px solid #d7e3e0;padding:8pt;margin:10pt 0;break-inside:avoid;text-align:center}figure img{max-width:100%;max-height:94mm;object-fit:contain}figcaption{font-size:9pt;color:#465c70}pre{padding:8pt;background:#edf3f2;white-space:pre-wrap;font-size:9pt}h2#abstract,h2[id$="-abstract"]{break-before:page}`;
  const page = await browser.newPage();
  await page.setContent(html, { waitUntil: 'load' });
  await page.addStyleTag({ content: css });
  await page.pdf({ path: path.join(exportsDir, 'Final_Project_Report.pdf'), printBackground: true,
    preferCSSPageSize: true, displayHeaderFooter: true, headerTemplate: '<span></span>',
    footerTemplate: '<div style="font:9px sans-serif;color:#465c70;width:100%;margin:0 17mm;text-align:right">M.Tech project report &nbsp; / &nbsp; <span class="pageNumber"></span></div>' });
  await page.close();
}

(async () => {
  fs.mkdirSync(exportsDir, { recursive: true });
  const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH || '/usr/bin/chromium', args: ['--no-sandbox'] });
  try {
    await diagrams(browser);
    await deck();
    await report(browser);
  } finally {
    await browser.close();
    fs.rmSync(work, { recursive: true, force: true });
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
