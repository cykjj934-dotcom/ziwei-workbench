// 交叉核验：用 iztro（独立 TS 实现）生成排盘基准
// 用法：node tools/xcheck_iztro.js [cases.json]
const fs = require('fs');
const path = require('path');
const snapshot = path.resolve(__dirname, '../../04_第三方源码库_repos/iztro/lib');
const { astro } = require(process.env.IZTRO_LIB || snapshot);
const casesIn = JSON.parse(fs.readFileSync(process.argv[2] || 'tools/cases.json', 'utf8'));
const cases = [];
for (const c of casesIn) {
  const solar = c.solar, t = c.timeIndex, g = c.gender;
  try {
    const a = astro.bySolar(solar, t, g, true, 'zh-CN');
    const palaces = a.palaces.map(p => ({
      name: p.name,
      ganzhi: p.heavenlyStem + p.earthlyBranch,
      major: p.majorStars.map(s => s.name + (s.mutagen || '')),
      minor: p.minorStars.map(s => s.name + (s.mutagen || '')),
      decadal: p.decadal.range.join('-'),
    }));
    cases.push({ solar, timeIndex: t, gender: g, tag: c.tag, ju: a.fiveElementsClass,
                 soulStar: a.soul, bodyStar: a.body, palaces });
  } catch (e) {
    cases.push({ solar, timeIndex: t, gender: g, tag: c.tag, error: String(e) });
  }
}
console.log(JSON.stringify(cases, null, 1));
