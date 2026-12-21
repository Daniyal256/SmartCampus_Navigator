// Run against a local Streamlit process. No browser download is needed with Chrome installed.
const { chromium } = require('playwright-core');
const assert = require('node:assert/strict');
const path = require('node:path');
const url = process.env.E9_URL || 'http://127.0.0.1:8501';
const output = name => path.resolve(__dirname,'../../docs/screenshots/phase5',name+'.png');

async function run(browser) {
    const page = await browser.newPage({viewport:{width:1490,height:1010}});
    page.setDefaultTimeout(22000);
    const errors = [], models = [], warnings = new Set();
    page.on('pageerror',error=>errors.push(error.message));
    page.on('console',msg=>{
        if (msg.type()==='error') errors.push(msg.text());
        if (msg.type()==='warning') warnings.add(msg.text().slice(0,130));
    });
    page.on('response',r=>{
        if (r.status()>=400) errors.push(r.status()+' '+r.url());
        if (r.url().includes('e9_campus.glb')) models.push(r);
    });
    page.on('requestfailed',r=>errors.push(r.url()+' '+r.failure().errorText));
    const map = page.frameLocator('iframe[title*="e9_map"]');
    const get = id => map.locator('#'+id);
    const click = text => page.getByText(text,{exact:true}).first().click();
    const canvas = map.locator('canvas');
    async function modelTransfer(returning=false) {
        const frame = page.frames().find(f=>f.url().includes('e9_map'));
        const sizes = await frame.evaluate(()=>performance.getEntriesByType('resource')
            .filter(r=>r.name.includes('e9_campus.glb')).map(r=>[r.transferSize,r.decodedBodySize]));
        if (returning && !sizes.length) {
            assert.equal(models.length,1);
            console.log('GLB reused from Cache Storage without a network transfer');
            return;
        }
        assert.equal(sizes.length,1);
        assert.equal(sizes[0][1],require('node:fs').statSync(path.resolve(__dirname,'../../blender/e9_campus.glb')).size);
        console.log('Transferred / decoded GLB bytes:',sizes[0]);
    }
    const screenshot = async name=>{
        await page.waitForTimeout(600);
        await page.screenshot({path:output(name)});
    };
    async function choose(name,text) {
        const input = page.getByRole('combobox',{name,exact:true});
        await input.click();
        await input.fill(text);
        await page.getByRole('option').filter({hasText:text}).first().click();
        await page.keyboard.press('Escape');
        await page.getByRole('listbox').waitFor({state:'hidden'});
    }
    async function route(start,goal,cost,algorithm='astar') {
        const label = start+' to '+goal+' · '+algorithm+' · '+cost;
        await map.locator('canvas[aria-label="'+label+'"]').waitFor();
        await get('status').waitFor({state:'hidden'});
        if (cost!=='no route') await page.getByText(cost,{exact:true}).first().waitFor();
        const details = await canvas.getAttribute('aria-description');
        await page.waitForTimeout(350);
        if (cost==='no route'||start===goal) assert.match(details,/Route: none/);
        console.log(label,details);
        return details;
    }
    const pinPosition = () => map.locator('[data-node="N17"]').getAttribute('style');
    async function move(button) {
        const box = await canvas.boundingBox();
        const x=box.x+105,y=box.y+115;
        await page.mouse.move(x,y);
        await page.mouse.down({button});
        await page.mouse.move(x+46,y+26,{steps:4});
        await page.mouse.up({button});
    }
    async function changed(action) {
        const before = await pinPosition();
        await action();
        await page.waitForTimeout(450);
        assert.notEqual(await pinPosition(),before);
    }

    try {
        const begin = Date.now();
        await page.goto(url,{waitUntil:'domcontentloaded'});
        await route('N01','N03','77.244 m');
        console.log('First rendered map (ms):',Date.now()-begin,'GLB responses:',models.length);
        assert.equal(models.length,1);
        assert.equal(models[0].status(),200);
        await modelTransfer();
        assert.equal(await map.locator('.tag').count(),25);
        await screenshot('campus');
        const initial = await pinPosition();
        await changed(()=>move('left'));
        await changed(()=>move('right'));
        await changed(()=>page.mouse.wheel(0,-150));
        await get('reset').click();
        await page.waitForTimeout(450);
        assert.equal(await pinPosition(),initial);
        await changed(()=>get('plan').click());
        await changed(()=>get('iso').click());
        await get('full').click();
        await map.getByText('Exit fullscreen',{exact:true}).waitFor();
        await get('full').click();
        await map.getByText('Fullscreen',{exact:true}).waitFor();
        await get('names').uncheck();
        assert.equal(await map.locator('.tag:visible').count(),0);
        await get('names').check();
        await get('junctions').check();
        await get('transparent').check();
        await get('plan').click();
        await page.waitForTimeout(500);
        await screenshot('layers');
        await get('transparent').uncheck();
        await get('junctions').uncheck();
        await get('reset').click();
        await map.locator('[data-node="N19"]').click();
        await get('useStart').click();
        await map.locator('canvas[aria-label^="N19 to N03"]').waitFor();
        await choose('Destination','N21');
        assert.match(await route('N19','N21','57.544 m'),/Route: E63\./);
        await get('fit').click();
        await page.waitForTimeout(500);
        await screenshot('e63');
        await choose('Blocked paths','E63');
        const detour = await route('N19','N21','108.679 m');
        assert.match(detour,/E48, E49, E55, E52.*Blocked: E63/);
        await get('fit').click();
        await screenshot('detour');
        await click('Reopen all paths');
        await route('N19','N21','57.544 m');
        await choose('Start','N21');
        await route('N21','N21','0.000 m');
        assert.equal(await map.locator('.both').count(),1);
        await choose('Destination','N19');
        await route('N21','N19','57.544 m');
        await click('Strict step-free');
        await route('N21','N19','no route');
        await click('Avoid stairs');
        await route('N21','N19','57.544 m');
        await click('Standard');
        await choose('Blocked paths','E63');
        await route('N21','N19','108.679 m');
        await choose('Blocked paths','E48');
        await route('N21','N19','no route');
        assert.equal(await map.locator('.cross').count(),2);
        await page.getByRole('button',{name:'Reopen all paths'}).click();
        await page.getByRole('button',{name:'Reopen all paths'}).waitFor({state:'hidden'});
        await route('N21','N19','57.544 m');
        await get('plan').click();
        await page.waitForTimeout(450);
        const before = await pinPosition();
        for (const [name,id] of [['BFS','bfs'],['DFS','dfs'],['UCS','ucs'],['Dijkstra','bidirectional'],['A*','astar']]) {
            await choose('Algorithm',name);
            await route('N21','N19',id==='dfs'?'108.679 m':'57.544 m',id);
            assert.equal(await pinPosition(),before);
        }
        console.log('GLB responses through routing changes:',models.length);
        assert.equal(models.length,1);
        await click('2D graph');
        await page.locator('[data-testid="stImage"] img').waitFor();
        await page.getByText('57.544 m',{exact:true}).waitFor();
        await click('3D campus');
        await route('N21','N19','57.544 m');
        console.log('GLB responses after returning from 2D:',models.length);
        await modelTransfer(true);
        await click('Live comparison');
        await page.locator('[data-testid="stPlotlyChart"]').first().waitFor();
        await page.locator('[data-testid="stDataFrame"]').first().waitFor();
        await click('Saved benchmarks');
        await page.getByText('Saved benchmarks · E-9',{exact:true}).waitFor();
        await page.locator('[data-testid="stPlotlyChart"]').first().waitFor();
        await page.locator('[data-testid="stDataFrame"]').first().waitFor();
        await click('Route planner');
        await route('N21','N19','57.544 m');
        assert.equal(await page.locator('[data-testid="stException"]').count(),0);
        assert.deepEqual(errors,[]);
        console.log('Browser checks passed');
    } catch (error) {
        console.log('frames',page.frames().map(f=>f.url()));
        await page.screenshot({path:path.resolve(__dirname,'../../outputs/browser-debug.png')});
        throw error;
    } finally {
        console.log('Errors / failed requests:',errors,'Warnings:',[...warnings]);
        await page.close();
    }
}

(async()=>{
    const browser = await chromium.launch({channel:process.env.E9_BROWSER || 'chrome',headless:true,
        args:['--enable-unsafe-swiftshader']});
    try { await run(browser); } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1;});
