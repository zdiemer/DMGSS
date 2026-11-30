// Observation-only Playwright probe. ROM execution and state transitions are CSS.
const fs = require('node:fs');
const crypto = require('node:crypto');
const pw = require(process.env.PLAYWRIGHT_MODULE || '/app/node_modules/playwright');
const root = process.argv[2];
const manifest = JSON.parse(fs.readFileSync(root + '/manifest.json'));
for (const [file, hash] of Object.entries(manifest.files)) {
  if (crypto.createHash('sha256').update(fs.readFileSync(root + '/' + file)).digest('hex') !== hash) throw Error('Changed input: ' + file);
}
const selected = process.argv.slice(3);
if (selected.some(name => !manifest.cases.some(f => f.name === name))) throw Error('Unknown fixture selection');
const delay = ms => new Promise(resolve => setTimeout(resolve, ms));
const stages = ['pc','pc1','pc2','opcode','raw-opcode','imm','upper','bus-pc','bus-pc1','bus-pc2','ram-bus-pc-word','ram-bus-pc1-word','ram-bus-pc2-word','bus-address','bus-address2','ram-bus-address-word','ram-bus-address2-word','read','read2','ram-write-low','ram-write-high','enabled','writing','word'];
async function snapshot(page, fields) {
  return page.evaluate(({fields, stages}) => {
    const read = (el, names) => {
      const style = getComputedStyle(el);
      return Object.fromEntries(names.map(name => {
        const raw = style.getPropertyValue('--' + name).trim(), value = Number(raw);
        if (!raw || !Number.isFinite(value)) throw Error('Invalid field ' + name + ': ' + raw);
        return [name, value];
      }));
    };
    return {state:read(document.querySelector('#result'), fields), stages:[...document.querySelectorAll('.pipeline-data')].map(el => read(el, stages))};
  }, {fields, stages});
}
(async () => {
  const results = [];
  for (const engine of ['chromium','webkit']) {
    for (const fixture of manifest.cases.filter(f => !selected.length || selected.includes(f.name))) {
      const result = {engine, case:fixture.name, stateChecks:0, stageChecks:0, failures:[]};
      const browser = await pw[engine].launch({headless:true});
      try {
        const samples = {};
        for (const variant of ['reference','anchor']) {
          result.variant = variant;
          const context = await browser.newContext({javaScriptEnabled:false, viewport:{width:390,height:844}, isMobile:true, hasTouch:true});
          const page = await context.newPage();
          const requests = [];
          page.on('request', r => { if (!r.url().startsWith('file:')) requests.push(r.url()); });
          await page.goto('file://' + root + '/' + fixture.name + '-' + variant + '.html');
          samples[variant] = [];
          for (const alternate of fixture.samples || [false,true,false]) {
            if (await page.locator('#alternate').isChecked() !== alternate) await page.locator('label').tap();
            let prior = null, current;
            const deadline = Date.now() + 30000;
            do {
              await delay(200);
              current = await snapshot(page, fixture.fields);
              if (prior && JSON.stringify(prior) === JSON.stringify(current)) break;
              prior = current;
            } while (Date.now() < deadline);
            samples[variant].push(current);
            if (current.stages.length !== manifest.steps) throw Error('Unexpected stage count');
          }
          if (await page.locator('script').count() || requests.length) throw Error('Runtime script or request');
          await context.close();
        }
        for (let sample=0; sample<samples.reference.length; sample++) {
          for (const field of fixture.fields) {
            result.stateChecks++;
            const actual = samples.anchor[sample].state[field], expected = samples.reference[sample].state[field];
            if (actual !== expected) result.failures.push({sample,field,actual,expected});
          }
          for (let stage=0; stage<manifest.steps; stage++) {
            for (const field of stages) {
              const actual = samples.anchor[sample].stages[stage][field], expected = samples.reference[sample].stages[stage][field];
              // Packed data words outside RAM are unused and need not agree.
              if (field.startsWith('ram-') && !field.includes('write')) {
                const lane = field.match(/^ram-bus-(.+)-word$/)[1];
                const address = samples.reference[sample].stages[stage]['bus-' + lane];
                if (!(address>=0x8000 && address<0xa000 || address>=0xc000 && address<0xe000 || fixture.ram_size && address>=0xa000 && address<0xc000)) continue;
              }
              // Write results also include unused words for non-RAM accesses.
              if (field.startsWith('ram-write')) continue;
              result.stageChecks++;
              if (actual !== expected) result.failures.push({sample,stage,field,actual,expected});
            }
          }
        }
        for (const variant of ['reference','anchor']) {
          for (const [field, expected] of Object.entries(fixture.expected)) {
            const actual = samples[variant][0].state[field];
            if (actual !== expected) result.failures.push({variant,field,actual,expected,kind:'literal expectation'});
          }
        }
        fs.writeFileSync(root + '/' + engine + '-' + fixture.name + '-snapshots.json', JSON.stringify(samples));
        result.passed = !result.failures.length;
      } catch(error) { result.error = String(error); result.passed = false; }
      finally { await browser.close(); }
      results.push(result);
      fs.writeFileSync(root + '/result.json', JSON.stringify(results,null,2));
      console.log(JSON.stringify(result));
    }
  }
  if (results.some(r => !r.passed)) process.exitCode=1;
})().catch(error => {console.error(error); process.exitCode=1;});
