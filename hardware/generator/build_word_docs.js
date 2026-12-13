// Builds the Arabic Word files: EMPULSE device design + handoff report
const fs = require('fs');
const path = require('path');
const {
  Document, Packer, Paragraph, TextRun, ImageRun, Table, TableRow, TableCell, WidthType, ShadingType,
  AlignmentType, HeadingLevel, PageOrientation, LevelFormat, BorderStyle, PageBreak, Footer, PageNumber,
} = require('docx');

const IMG = '/home/user/sync-pemf-hemodynamics/hardware/images';
const OUT = process.argv[2] || '/mnt/project-files/empulse-hardware';
const FONT = { ascii: 'Arial', hAnsi: 'Arial', cs: 'Arial', eastAsia: 'Arial' };
const PR = 'https://github.com/husham-eng/sync-pemf-hemodynamics/pull/6';

// ---------- helpers ----------
function runs(text, o = {}) {
  // **bold** segments
  return text.split(/(\*\*[^*]+\*\*)/).filter(Boolean).map(seg => {
    const b = seg.startsWith('**');
    const t = b ? seg.slice(2, -2) : seg;
    return new TextRun({ text: t, bold: b || o.bold, boldComplexScript: b || o.bold, font: FONT, rightToLeft: true,
      size: o.size || 22, sizeComplexScript: o.size || 22, color: o.color, italics: o.italic });
  });
}
const P = (t, o = {}) => new Paragraph({ bidirectional: true, alignment: o.align || AlignmentType.START,
  spacing: { after: o.after ?? 120, line: 300 }, children: runs(t, o), keepNext: o.keepNext });
const H1 = t => new Paragraph({ heading: HeadingLevel.HEADING_1, bidirectional: true, children: runs(t, { size: 32, bold: true, color: '1F4E79' }) });
const H2 = t => new Paragraph({ heading: HeadingLevel.HEADING_2, bidirectional: true, children: runs(t, { size: 26, bold: true, color: '2E75B6' }) });
const B = (t, lvl = 0) => new Paragraph({ bidirectional: true, numbering: { reference: 'bul', level: lvl }, spacing: { after: 60, line: 290 }, children: runs(t) });
const N = (t) => new Paragraph({ bidirectional: true, numbering: { reference: 'num', level: 0 }, spacing: { after: 60, line: 290 }, children: runs(t) });
const Cap = t => P(t, { align: AlignmentType.CENTER, size: 18, italic: true, color: '555555', after: 200 });
function Img(file, wpx, caption) {
  const buf = fs.readFileSync(path.join(IMG, file));
  const { w, h } = pngSize(buf);
  return [new Paragraph({ alignment: AlignmentType.CENTER, keepNext: true, spacing: { after: 60 },
    children: [new ImageRun({ type: 'png', data: buf, transformation: { width: wpx, height: Math.round(wpx * h / w) },
      altText: { title: caption, description: caption, name: file } })] }), Cap(caption)];
}
function pngSize(buf) { return { w: buf.readUInt32BE(16), h: buf.readUInt32BE(20) }; }
function Warn(t) {
  return new Paragraph({ bidirectional: true, spacing: { before: 120, after: 160, line: 300 },
    shading: { type: ShadingType.CLEAR, fill: 'FFF3E0', color: 'auto' },
    border: { right: { style: BorderStyle.SINGLE, size: 18, color: 'E65100', space: 6 } },
    children: runs(t, { color: '8A2B00' }) });
}
function Tbl(headers, rows, widths, total = 9026) {
  const sum = widths.reduce((a, b) => a + b, 0);
  const w = widths.map(x => Math.round(x * total / sum));
  w[w.length - 1] += total - w.reduce((a, b) => a + b, 0);
  const border = { style: BorderStyle.SINGLE, size: 4, color: 'BFBFBF' };
  const borders = { top: border, bottom: border, left: border, right: border };
  const cell = (t, i, head) => new TableCell({ width: { size: w[i], type: WidthType.DXA }, borders,
    shading: head ? { type: ShadingType.CLEAR, fill: 'DEEAF6', color: 'auto' } : undefined,
    margins: { top: 50, bottom: 50, left: 90, right: 90 },
    children: [new Paragraph({ bidirectional: true, children: runs(String(t), { size: 18, bold: head }) })] });
  return new Table({ width: { size: total, type: WidthType.DXA }, columnWidths: w, visuallyRightToLeft: true,
    rows: [new TableRow({ tableHeader: true, children: headers.map((h, i) => cell(h, i, true)) }),
      ...rows.map(r => new TableRow({ cantSplit: true, children: r.map((c, i) => cell(c, i, false)) }))] });
}
const gap = () => P('', { after: 60 });
const PB = () => new Paragraph({ children: [new PageBreak()] });

const styles = {
  default: { document: { run: { font: 'Arial', size: 22 } } },
  paragraphStyles: [
    { id: 'Title', name: 'Title', basedOn: 'Normal', run: { font: 'Arial', size: 44, bold: true, color: '1F4E79' }, paragraph: { spacing: { before: 0, after: 200 }, keepNext: true } },
    { id: 'Heading1', name: 'Heading 1', basedOn: 'Normal', next: 'Normal', quickFormat: true, run: { font: 'Arial', size: 32, bold: true, color: '1F4E79' }, paragraph: { spacing: { before: 320, after: 140 }, keepNext: true, outlineLevel: 0 } },
    { id: 'Heading2', name: 'Heading 2', basedOn: 'Normal', next: 'Normal', quickFormat: true, run: { font: 'Arial', size: 26, bold: true, color: '2E75B6' }, paragraph: { spacing: { before: 220, after: 100 }, keepNext: true, outlineLevel: 1 } },
  ],
};
const numbering = { config: [
  { reference: 'bul', levels: [
    { level: 0, format: LevelFormat.BULLET, text: '•', alignment: AlignmentType.START, style: { paragraph: { indent: { start: 540, hanging: 270 } } } },
    { level: 1, format: LevelFormat.BULLET, text: '◦', alignment: AlignmentType.START, style: { paragraph: { indent: { start: 1080, hanging: 270 } } } }] },
  { reference: 'num', levels: [{ level: 0, format: LevelFormat.DECIMAL, text: '%1.', alignment: AlignmentType.START, style: { paragraph: { indent: { start: 540, hanging: 360 } } } }] },
] };
const footer = new Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER, children: [
  new TextRun({ children: [PageNumber.CURRENT], font: FONT, size: 18 })] })] });
const portrait = { page: { size: { width: 11906, height: 16838 }, margin: { top: 1300, bottom: 1300, left: 1440, right: 1440 } } };
const landscape = { page: { size: { width: 11906, height: 16838, orientation: PageOrientation.LANDSCAPE }, margin: { top: 1000, bottom: 1000, left: 1000, right: 1000 } } };
const Title = (t, sub) => [
  new Paragraph({ style: 'Title', bidirectional: true, alignment: AlignmentType.CENTER, children: runs(t, { size: 44, bold: true, color: '1F4E79' }) }),
  P(sub, { align: AlignmentType.CENTER, color: '555555', after: 300 })];

// =====================================================================================
// 1. DESIGN DOCUMENT
// =====================================================================================
const bom = fs.readFileSync('/home/user/sync-pemf-hemodynamics/hardware/fabrication/BOM.csv', 'utf8').trim().split('\n').slice(1)
  .map(l => l.match(/("([^"]*)"|[^,]*)(,|$)/g).map(x => x.replace(/,$/, '').replace(/^"|"$/g, '')));
const onboard = bom.filter(r => r[4] !== 'off-board').map(r => [r[1], r[2], r[3], r[4]]);
const modules = bom.filter(r => r[4] === 'off-board').map(r => [r[1], r[3], r[6]]);

const d1 = [
  ...Title('جهاز EMPULSE لاختبار المجال المغناطيسي النابض المتزامن مع القلب',
    'التصميم الكامل: الدائرة الإلكترونية، لوحة PCB، الشكل المتوقع، المطبِّقات والأقطاب وأجهزة القياس، البرمجيات · الإصدار 1.0 · 13 ديسمبر 2026 · إعداد: حسام سعيد'),
  Warn('**تنبيه:** هذا نموذج بحثي للتجارب المخبرية على الأوعية المعزولة (ex-vivo) فقط، وليس جهازاً طبياً ولا يُستخدم على الإنسان. البرنامج لم يُختبر بعد على العتاد الحقيقي، ومسارات اللوحة رُسمت آلياً وتحتاج مراجعة قبل التصنيع.'),

  H1('1. الهدف وفكرة الجهاز'),
  P('يهدف الجهاز إلى اختبار سؤال واحد بشكل قاطع: **هل يوسّع المجال المغناطيسي النابض (PEMF) وعاءً دموياً حقيقياً، وهل يعطي التزامن مع نبضة القلب فائدة إضافية مقارنةً بالنبض غير المتزامن والتعرض الوهمي (Sham)؟**'),
  P('يُثبَّت شريان معزول من المسلخ (غنم أو بقر) على قُنيتين داخل حمّام أعضاء بمحلول كربس عند 37°م، ويُروّى بتدفق نابض. يحيط بالحمّام ملف (Solenoid) يولّد المجال، ويتحكم ESP32 في توقيت النبضة بالنسبة لنبضة القلب (اصطناعية أو من ECG أو PPG أو من ضغط الدورة). تقيس كاميرا قطر الوعاء نبضة بنبضة، وتُسجَّل الضغوط والحرارة والمجال وتيار الملف في ملف CSV واحد.'),
  ...Img('concept_system.png', 600, 'شكل 1: الشكل المتوقع للمنظومة كاملة: الحاسوب، صندوق التحكم، حمّام الأعضاء مع الملف، دورة التروية، الكاميرا، ومصادر توقيت القلب'),

  H1('2. مكوّنات المنظومة'),
  Tbl(['الجزء', 'الوظيفة', 'ملاحظات'], [
    ['صندوق التحكم', 'لوحة EMPULSE + ESP32 + مشغّل BTS7960 + مزود 24 فولت + زر طوارئ', 'كل الحساسات تدخل من اللوحة الأمامية'],
    ['المطبِّق (الملف)', 'يولّد المجال المغناطيسي حول الوعاء', 'ملف حول الحمّام: 600 لفة، قطر 60 مم، حتى 4 أمبير ≈ 50 ملي تسلا'],
    ['حمّام الأعضاء', 'يحفظ الشريان حياً: كربس 37°م، 95% O₂ / 5% CO₂', 'غلاف مائي لثبات الحرارة'],
    ['دورة التروية', 'خزان ← مضخة نابضة ← غرفة مرونة ← P1 ← الشريان ← P2 ← مقاومة ← خزان', 'المضخة متزامنة مع القلب الاصطناعي'],
    ['الكاميرا', 'قياس القطر الخارجي للوعاء بدقة دون البكسل', '60 إطار/ث على الأقل + عدسة ماكرو؛ LED التزامن ظاهر في الصورة'],
    ['الحاسوب', 'bench_gui.py للتحكم والرسم والتسجيل، وdiameter_tracker.py لتحليل الفيديو', 'بروتوكول معمّى وعشوائي'],
  ], [2, 4, 4]),
  gap(),

  H1('3. المطبِّقات والأقطاب وأجهزة القياس'),
  P('**المطبِّق هو الملف وليس الأقطاب.** المجال المغناطيسي يمر عبر النسيج دون تلامس ودون تيار كهربائي مباشر. أما الأقطاب الكهربائية فهي لقياس تخطيط القلب فقط (لتوقيت النبضة) ولا تمرر أي تيار للنسيج.'),
  ...Img('concept_details.png', 600, 'شكل 2: (A) خيارات المطبِّق، (B) اللوحة الأمامية لصندوق التحكم، (C) مسار الإشارة'),
  H2('3.1 خيارات المطبِّق'),
  B('**A1 ملف حول الحمّام (موصى به):** 600 لفة من سلك نحاس 0.8 مم على أنبوب PVC قطره 60 مم وطوله 60 مم. المجال ≈ μ₀·N·I/L ≈ 50 ملي تسلا عند 4 أمبير، وهو منتظم تقريباً على طول الوعاء.'),
  B('**A2 ملفان متقابلان بقلب حديدي (التصميم السابق):** 500 لفة لكل ملف. عند فجوة 40 مم يكون المجال في المنتصف ≈ 5 ملي تسلا فقط، و10–50 ملي تسلا لا تتحقق إلا قرب سطح القطب (≤ 5 مم).'),
  B('**التعرض الوهمي (Sham):** لف الملف بسلكين معاً (Bifilar). المرحّل K1 يعكس نصف اللف، فيمر نفس التيار وتنتج نفس الحرارة لكن المجال ≈ صفر. هذا أهم ضابط تجريبي.'),
  B('**A3 حلقة شريانية لقياس الشد (اختياري):** حلقة من الشريان على خطافين متصلين بخلية حمل (HX711). نقص الشد = توسّع. ابدأ دائماً باختبار الحيوية: KCl 60 ملي مول ثم أسيتيل كولين.'),
  H2('3.2 أجهزة القياس'),
  Tbl(['الحساس', 'ماذا يقيس', 'المنفذ', 'المعايرة'], [
    ['DRV5055A3 (Hall)', 'المجال عند الوعاء، ±85 ملي تسلا', 'J8', 'أمام جاوسميتر؛ أمر ZERO والملف مطفأ'],
    ['MPX5050 × 2', 'الضغط قبل الوعاء وبعده (P1, P2)', 'J9, J10', 'عمود ماء أو زئبق'],
    ['DS18B20 × 2', 'حرارة الملف وحرارة الحمّام', 'J11, J12', 'مقارنة بميزان حرارة؛ القطع عند 45°م'],
    ['HX711 + خلية حمل', 'شد الحلقة الشريانية بالغرام', 'J15', 'TARE ثم CAL بوزن معروف'],
    ['AD8232 + 3 أقطاب', 'تخطيط القلب للتوقيت فقط', 'J13', 'استخدم محاكي ECG أو النبض الداخلي افتراضياً'],
    ['MAX30102', 'نبض بالإصبع (PPG) للتوقيت', 'J16', 'لا يحتاج'],
    ['كاميرا USB', 'قطر الوعاء نبضة بنبضة', 'الحاسوب', 'مسطرة في مجال الرؤية (mm/px)'],
    ['BTS7960 IS', 'تيار الملف', 'داخلي (GPIO2)', 'قارن بأميتر مرة واحدة'],
  ], [2.4, 3.2, 1.4, 3]),
  Warn('**الأقطاب على إنسان:** إذا وُضعت أقطاب ECG على شخص يجب أن تكون دائرة ECG معزولة طبياً (بطارية أو عازل USB) ومنفصلة عن مزود الملف. الوضع الافتراضي هو النبض الاصطناعي من ESP32 أو محاكي ECG.'),

  H1('4. الدائرة الإلكترونية'),
  P('رُسمت الدائرة في KiCad 7، وتم التحقق آلياً من أن قائمة التوصيلات المصدّرة من المخطط تطابق ملف التصميم design.py **دون أي خطأ**. المخطط كاملاً في الصفحة التالية (بالعرض)، وبصيغة PDF في مجلد fabrication.'),
  Tbl(['الكتلة', 'القطع', 'الوظيفة'], [
    ['القدرة', 'J1, F1 10A, D1 SB560, J2 E-STOP, U2 R-78E5.0, C1–C3', 'دخل 24 فولت، حماية من عكس القطبية، زر الطوارئ يقطع 24 فولت عن الملف والمضخة، ومنظّم 5 فولت'],
    ['استشعار الطوارئ', 'R22 100k / R23 12k', 'يخبر ESP32 (GPIO18) بأن 24 فولت مقطوعة'],
    ['قيادة الملف', 'U3 74AHCT125, J4, R2–R5', 'رفع مستوى الإشارة من 3.3 إلى 5 فولت لمشغّل BTS7960'],
    ['قياس التيار', 'R6, R7, D3', 'تيار الملف من طرف IS إلى GPIO2 مع حماية 3.3 فولت'],
    ['المرحّل الوهمي', 'K1 G2RL-2, Q2 BC337, D5, J7', 'مطفأ = ملفان متعاونان (فعّال)، مشغّل = متعاكسان (وهمي)'],
    ['المضخة', 'Q1 IRLZ44N, D4, J5', 'مضخة 24 فولت نابضة'],
    ['الحساسات', 'J8–J12, J15, R12–R17, C5–C7', 'Hall، ضغط × 2 (مقسم 2/3)، حرارة × 2، خلية حمل'],
    ['التزامن', 'J13, JP1, J14, J16, J17, D6', 'ECG (وحدة أو اصطناعي)، PPG، LED للكاميرا ومؤشر النبضة'],
  ], [1.6, 3.2, 5]),
];
const d1sch = [
  H2('4.1 المخطط الكهربائي'),
  ...Img('schematic.png', 800, 'شكل 3: المخطط الكهربائي الكامل (KiCad، مقاس A2؛ النسخة الأوضح في empulse_controller_schematic.pdf)'),
];
const pins = [
  ['26 / 27 / 14', 'RPWM / LPWM / EN', 'BTS7960 عبر 74AHCT125'], ['2', 'IS', 'تيار الملف'], ['13', 'PUMP', 'المضخة'],
  ['17', 'RELAY', 'المرحّل الوهمي (HIGH = وهمي)'], ['25 / 34', 'DAC_ECG / ECG_IN', 'ECG اصطناعي / دخل ECG (يختار JP1)'],
  ['36 / 39', 'LO+ / LO−', 'انفصال أقطاب AD8232'], ['35', 'HALL', 'المجال'], ['32 / 33', 'P1 / P2', 'الضغط'],
  ['4', 'SYNC_LED', 'LED الكاميرا والمؤشر'], ['15', 'OneWire', 'DS18B20'], ['18', 'ESTOP_SENSE', 'منخفض = الطوارئ مضغوط'],
  ['19 / 23', 'HX_DT / HX_SCK', 'خلية الحمل'], ['21 / 22', 'SDA / SCL', 'MAX30102'],
];
const d1b = [
  H2('4.2 خريطة منافذ ESP32'),
  Tbl(['GPIO', 'الإشارة', 'الوظيفة'], pins, [1.5, 2.5, 4]),
  gap(),
  H1('5. لوحة الدائرة المطبوعة (PCB)'),
  B('طبقتان، 135 × 115 مم، كل القطع ذات أرجل (THT) لسهولة اللحام يدوياً، 4 ثقوب M3.'),
  B('مسارات 24 فولت بعرض 1.8 مم، والأرضي مصبوب على الوجهين.'),
  B('كل المسارات ممدودة، و**0 أطراف غير موصولة** في فحص DRC. التنبيهات المتبقية شكلية: تداخل كتابة، وتوصيل حراري واحد عند U2.'),
  ...Img('pcb_top_assembled.png', 430, 'شكل 4: اللوحة من الأعلى مع القطع'),
  ...Img('pcb_top_bare.png', 430, 'شكل 5: الوجه العلوي: المسارات والثقوب'),
  ...Img('pcb_bottom_bare.png', 430, 'شكل 6: الوجه السفلي'),
  H2('5.1 قبل طلب التصنيع'),
  N('قِس المسافة بين صفّي أرجل لوحة ESP32-DevKitC التي لديك. التصميم يفترض 25.4 مم (DevKitC-V4 بـ 38 طرفاً). بعض النسخ المقلدة 22.86 أو 27.94 مم.'),
  N('اطلب سماكة نحاس 2 أونصة (2 oz).'),
  N('افتح المشروع في KiCad وشغّل DRC، واطلب من شخص آخر مراجعة المسارات لأنها رُسمت بمسار آلي.'),
  N('ارفع ملف empulse_controller_gerbers.zip إلى JLCPCB أو PCBWay كما هو.'),
  H2('5.2 التجميع والتشغيل الأول'),
  N('ابدأ بالقطع المنخفضة: المقاومات والدايودات وقاعدة U3، ثم الموصلات والترانزستورات والمرحّل، ثم C1 وU2 وقواعد ESP32.'),
  N('شغّل اللوحة **دون ESP32 ودون BTS7960**: يجب أن تقيس 5.0 فولت على C3، ونحو 2.6 فولت عند GPIO18 وزر الطوارئ مغلق، و0 فولت عند الضغط عليه.'),
  N('ركّب ESP32 وحمّل البرنامج، ثم اختبر بأمر MODE SYNC والملف غير موصول.'),
  N('وصّل BTS7960 والملف، وابدأ بمجال صغير (B 5)، وراقب حرارة الملف وتيار IS.'),

  H1('6. قائمة القطع (BOM)'),
  H2('6.1 القطع على اللوحة'),
  Tbl(['العدد', 'المرجع', 'القيمة', 'البصمة'], onboard, [0.8, 2.4, 2.4, 4.4]),
  gap(),
  H2('6.2 الوحدات والأجزاء الخارجية'),
  Tbl(['العدد', 'الجزء', 'ملاحظة'], modules, [0.8, 5, 4]),

  H1('7. البرمجيات'),
  H2('7.1 برنامج ESP32 (الإصدار 2.0)'),
  P('الملف: firmware/empulse_bench/empulse_bench.ino (Arduino core 3.x للـ ESP32). يعمل بحلقة تحكم 1 كيلوهرتز ويسجّل 200 عينة في الثانية.'),
  B('**الأنماط:** OFF، SHAM، CONT (مستمر)، ASYNC (نبض غير متزامن)، SYNC (متزامن مع القلب).'),
  B('**مصدر النبضة:** INT (قلب اصطناعي داخلي)، ECG، PRES (صعود الضغط)، PPG.'),
  B('**التحكم بالمجال:** تغذية أمامية + PI على قراءة حساس Hall، بشكل مربع أو نصف جيبي.'),
  B('**تكيّف التأخير:** خوارزمية Extremum Seeking تعدّل زمن التأخير بعد R حسب استجابة الوعاء القادمة من الكاميرا.'),
  B('**الحماية (تُقفل حتى أمر RESET):** حرارة الملف > 45°م، تيار > 6 أمبير، أو ضغط زر الطوارئ. المرحّل لا يتحرك إلا والتيار صفر.'),
  Tbl(['الأمر', 'الوظيفة'], [
    ['MODE OFF|SHAM|CONT|ASYNC|SYNC', 'نمط التحفيز'], ['TRIG INT|ECG|PRES|PPG', 'مصدر توقيت القلب'],
    ['B <mT>', 'المجال المطلوب (0–60)'], ['DELAY / WIDTH <ms>', 'التأخير بعد النبضة وعرض النبضة'],
    ['HR / HRV', 'معدل القلب الاصطناعي وتذبذبه'], ['ASYNC <Hz>', 'تردد النمط غير المتزامن'],
    ['ADAPT 1|0', 'تشغيل تكيّف التأخير'], ['ZERO / TARE / CAL <g>', 'تصفير Hall / تصفير ومعايرة خلية الحمل'],
    ['PUMP / SYSMS', 'قوة المضخة وزمن الانقباض'], ['KP / KI / FF / HALLSENS', 'معاملات التحكم وحساسية Hall'],
    ['RESET / INFO', 'مسح العطل / طباعة الإعدادات'],
  ], [3.5, 5]),
  P('أعمدة السجل: t_ms, beat, mode, delay, stim, Bset, Bmeas, duty, coil_A, relay, P1_mmHg, P2_mmHg, Tcoil, Tfluid, load_g, ppg_ir, ecg_lead_off, fault', { size: 18 }),
  H2('7.2 برنامج الحاسوب bench_gui.py'),
  P('واجهة تحكم بلغة Python (Tkinter + matplotlib): أزرار الأنماط، ضبط المجال والتوقيت، رسوم حية للمجال والتيار والضغط والشد، تسجيل CSV مع رقم العينة والملاحظات، ووضع محاكاة (--port SIM) للتدرّب دون عتاد.'),
  ...Img('bench_gui.png', 560, 'شكل 7: واجهة الحاسوب أثناء نمط SYNC على المحاكي'),
  H2('7.3 البروتوكول المعمّى'),
  P('ملف protocol_example.json: 5 دقائق خط أساس، ثم 6 حالات × 3 مجموعات، 3 دقائق لكل حالة و5 دقائق راحة بينها، بترتيب عشوائي جديد في كل مجموعة:'),
  Tbl(['الرمز', 'الحالة'], [['C0', 'وهمي (Sham)'], ['C1', 'ضابط زمني (بدون تحفيز)'], ['C2', 'مستمر'], ['C3', 'غير متزامن 1.3 هرتز'],
    ['C4', 'متزامن في الانقباض (تأخير 80 مللي ثانية)'], ['C5', 'متزامن في الانبساط (تأخير 450 مللي ثانية)']], [1.5, 6]),
  P('تظهر الحالات على الشاشة بحروف فقط (A، B، C…)، ويُحفظ المفتاح في ملف منفصل runs/<session>_KEY.json. لا تُطلع من يحلل الفيديو على المفتاح قبل انتهاء التحليل.'),
  H2('7.4 تحليل الفيديو'),
  P('diameter_tracker.py يقيس القطر ويرسل استجابة كل نبضة إلى الواجهة (--udp 127.0.0.1:5005)، وdilation_to_profile.py يحوّل النتائج إلى مدخلات لنموذج المحاكاة في مجلد simulation.'),

  H1('8. خطة التجربة المختصرة'),
  N('اختبار الحيوية: KCl 60 ملي مول (انقباض) ثم أسيتيل كولين (توسّع يعتمد على البطانة). استبعد العينة إن لم تستجب.'),
  N('المعايرة: Hall أمام جاوسميتر، الضغط أمام عمود ماء، المقياس بمسطرة في الصورة.'),
  N('تشغيل البروتوكول المعمّى على 6–8 شرايين على الأقل.'),
  N('المقياس الأساسي: التغير في القطر (ميكرومتر و%) خلال التحفيز مقارنةً بالوهمي، مع تسجيل حرارة الحمّام لاستبعاد التسخين.'),
  N('القرار: إذا لم يتجاوز التوسّع في C2–C5 ما في C0 بشكل واضح، فالفرضية لم تتحقق، وهذا بحد ذاته نتيجة قابلة للنشر.'),

  H1('9. الملفات وأماكنها'),
  Tbl(['المسار في المستودع', 'المحتوى'], [
    ['hardware/kicad/', 'مشروع KiCad: المخطط، اللوحة، المكتبات'],
    ['hardware/fabrication/', 'ملفات Gerber والثقوب (zip)، المخطط PDF، قائمة القطع CSV، تقرير DRC'],
    ['hardware/images/', 'كل الصور في هذا الملف'],
    ['hardware/generator/', 'سكربتات Python تعيد بناء المشروع كاملاً من design.py'],
    ['firmware/empulse_bench/', 'برنامج ESP32'],
    ['tools/', 'bench_gui.py، protocol_example.json، diameter_tracker.py، dilation_to_profile.py'],
  ], [3.5, 6]),
  P('طلب الدمج (Pull Request): ' + PR, { size: 20 }),
];

// =====================================================================================
// 2. HANDOFF REPORT
// =====================================================================================
const d2 = [
  ...Title('تقرير تسليم للجلسة التالية', 'مشروع: منظومة هجينة تشخيصية–علاجية لأمراض الدورة الطرفية · 13 ديسمبر 2026'),
  H1('1. الخلاصة'),
  P('الورقة البحثية (محاكاة فقط) أُرسلت إلى IEEE Access. للانتقال إلى إثبات تجريبي اخترنا تجارب على شرايين معزولة من المسلخ (ex-vivo)، وصُمم الجهاز الكامل لذلك: الدائرة، اللوحة، البرنامج، واجهة الحاسوب، والشكل المتوقع. **الخطوة التالية هي التصنيع والاختبار على الطاولة، ثم أول تجربة حيوية.**'),
  H1('2. ما تم إنجازه'),
  Tbl(['العمل', 'الحالة', 'المكان'], [
    ['ورقة IEEE Access (الإصدار 5)', 'أُرسلت؛ التسجيل المسبق في OSF ينتظر الموافقة', 'ieee-access-manuscript/submission/'],
    ['نموذج المحاكاة الهيموديناميكي (Python)', 'مكتمل ومدموج', 'simulation/ في المستودع'],
    ['خطة التحقق المخبري (ex-vivo)', 'مكتملة', 'مستند Claude: artifact/34mbhpcS8h7H8mLvcrisjY'],
    ['تصميم الدائرة واللوحة (KiCad)', 'مكتمل، فحص التوصيلات 0 أخطاء، 0 أطراف غير موصولة', 'hardware/ (طلب دمج #6)'],
    ['برنامج ESP32 الإصدار 2.0', 'مكتوب؛ **لم يُترجم بعد ببيئة ESP32 ولم يُجرَّب على عتاد**', 'firmware/empulse_bench/'],
    ['واجهة الحاسوب والبروتوكول المعمّى', 'مكتملة وجُرّبت على المحاكي', 'tools/bench_gui.py'],
    ['ملف Word للتصميم', 'مكتمل', 'EMPULSE_device_design_AR.docx'],
  ], [3.5, 4, 3.5]),
  gap(),
  H1('3. قرارات اتُّخذت ويجب احترامها'),
  B('الورقة الحالية دراسة نمذجة فقط؛ الجزء التشخيصي (SPG/RVG) أُجّل لورقة لاحقة.'),
  B('النماذج الصناعية (السيليكون، الهلاميات) لا تُعد دليلاً على تأثير حيوي؛ المطلوب أوعية حقيقية: شرايين غنم أو بقر من المسلخ (لا خنازير في السعودية)، ويمكن لاحقاً CAM أو خلايا HUVEC.'),
  B('إذا لم يوسّع المجال الأوعية الحقيقية فلن يستمر البحث في هذا الاتجاه.'),
  B('التجارب على الإنسان أو الحيوان غير ممكنة حالياً لأسباب مادية.'),
  B('المطبِّق هو الملف؛ الأقطاب للتوقيت فقط.'),
  H1('4. حقائق تقنية مهمة'),
  B('الملفان بالقلب الحديدي يعطيان ≈ 4.8 ملي تسلا في المنتصف؛ للوصول إلى 10–50 ملي تسلا استخدم الملف حول الحمّام (600 لفة، 60 مم، 4 أمبير ≈ 50 ملي تسلا).'),
  B('عند 10–50 ملي تسلا وترددات 1–50 هرتز التسخين بالحث مهمل، فالمواد التي تتمدد بالحرارة لن تستجيب.'),
  B('المحاكاة: أفضل توقيت ≈ 0.25 من الدورة (الانقباض)، وميزة التزامن صغيرة في PAD وتختفي إذا كان زمن استجابة الوعاء > 0.5 ثانية. لذلك **قِس مقدار التوسّع وزمن الاستجابة τ** في التجارب.'),
  B('Freerouting (برنامج رسم المسارات الجاهز) مُنع تشغيله في بيئة العمل، لذلك كُتب موجّه مسارات خاص (autoroute.py).'),
  B('حساس Hall: DRV5055A3 عند 3.3 فولت = 7.5 مللي فولت/ملي تسلا (±85 ملي تسلا). A1 يتشبع عند ±21 ملي تسلا.'),
  H1('5. أمور مفتوحة'),
  Tbl(['البند', 'من', 'ملاحظة'], [
    ['مراجعة ودمج طلب الدمج #6', 'المستخدم', PR],
    ['قياس مسافة صفّي أرجل ESP32 لديك', 'المستخدم', 'التصميم يفترض 25.4 مم'],
    ['ترجمة البرنامج ورفعه إلى ESP32', 'المستخدم / الجلسة التالية', 'Arduino IDE 2 + esp32 3.x + المكتبات المذكورة'],
    ['مراجعة المسارات قبل التصنيع', 'شخص ثانٍ', 'رُسمت آلياً'],
    ['اعتماد التسجيل المسبق في OSF', 'OSF', 'osf.io/9ntzx'],
    ['صورة شخصية بدقة أعلى للورقة', 'المستخدم', 'المرسلة 180×224 بكسل'],
    ['ترتيب الحصول على شرايين من المسلخ ونقلها في كربس بارد', 'المستخدم', 'خلال ساعة إلى ساعتين من الذبح'],
  ], [4, 2.5, 4]),
  gap(),
  H1('6. الخطوات التالية المقترحة (بالترتيب)'),
  N('دمج طلب الدمج #6 وطلب تصنيع اللوحة وشراء القطع من قائمة BOM.'),
  N('تجميع اللوحة، والتشغيل الأول دون ESP32 وBTS7960، ثم رفع البرنامج.'),
  N('لف الملف حول الحمّام وقياس المجال بجاوسميتر، وضبط معاملات PI (KP, KI, FF).'),
  N('تجربة النظام كاملاً بأنبوب سيليكون (اختبار هندسي فقط)، والتحقق من الكاميرا والتسجيل والبروتوكول.'),
  N('أول شريان من المسلخ: اختبار الحيوية (KCl ثم أسيتيل كولين)، ثم البروتوكول المعمّى.'),
  N('تحليل النتائج وإدخال مقدار التوسّع وτ في نموذج المحاكاة، وتحديد هل يستمر البحث.'),
  H1('7. أماكن الملفات'),
  B('المستودع: github.com/husham-eng/sync-pemf-hemodynamics (الفرع claude/empulse-controller-hardware حتى الدمج).'),
  B('ملفات المشروع المشتركة: /mnt/project-files/empulse-hardware/ (هذا التقرير، ملف Word للتصميم، الصور، Gerber، BOM).'),
  B('ملفات الورقة: /mnt/project-files/ieee-access-manuscript/ ؛ المحاكاة: /mnt/project-files/limb-flow-sim/.'),
  B('ذاكرة المشروع محدّثة بهذه المعلومات لتقرأها الجلسة التالية تلقائياً.'),
];

async function main() {
  fs.mkdirSync(OUT, { recursive: true });
  const doc1 = new Document({ creator: 'Husham Saied', title: 'EMPULSE device design', styles, numbering,
    sections: [
      { properties: portrait, footers: { default: footer }, children: d1 },
      { properties: landscape, footers: { default: footer }, children: d1sch },
      { properties: portrait, footers: { default: footer }, children: d1b },
    ] });
  fs.writeFileSync(path.join(OUT, 'EMPULSE_device_design_AR.docx'), await Packer.toBuffer(doc1));
  const doc2 = new Document({ creator: 'Husham Saied', title: 'Handoff report', styles, numbering,
    sections: [{ properties: portrait, footers: { default: footer }, children: d2 }] });
  fs.writeFileSync(path.join(OUT, 'Handoff_report_next_session_AR.docx'), await Packer.toBuffer(doc2));
  console.log('written to', OUT);
}
main();
