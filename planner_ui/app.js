"use strict";
const byId = id => document.getElementById(id);
const names = {general:"General Ontario", student:"Student", employee:"Employee",
    business_sole:"Sole proprietor", business_ccpc:"Corporation owner"};
const money = new Intl.NumberFormat("en-CA", {style:"currency", currency:"CAD"});
const objectives = {best_tax:"Lowest estimated tax", best_projected_gain:"Highest projected gain"};
let examples, current;

function labelFor(key) {
    return key.replaceAll("_", " ").replace(/\b(rrsp|fhsa|tfsa|resp|cca)\b/gi, s => s.toUpperCase())
        .replace(/^./, s => s.toUpperCase());
}
function node(tag, text, parent) {
    const el = document.createElement(tag);
    if (text !== undefined) el.textContent = text;
    parent.append(el);
    return el;
}
function section(parent, title) {
    const d = node("details", undefined, parent);
    node("summary", title, d);
    return d;
}
function field(parent, group, key) {
    const initial = group[key];
    const label = node("label", labelFor(key), parent);
    const input = node("input", undefined, label);
    if (typeof initial === "boolean") {
        input.type = "checkbox";
        input.checked = initial;
    } else {
        input.type = typeof initial === "number" ? "number" : "text";
        input.step = "any";
        input.required = true;
        input.value = initial;
        input.readOnly = typeof initial === "string" || key === "year";
    }
    input.oninput = () => {
        group[key] = input.type === "checkbox" ? input.checked :
            input.type === "number" ? input.valueAsNumber : input.value;
    };
}
function loadCase() {
    current = JSON.parse(JSON.stringify(examples[byId("case").value]));
    const fields = byId("fields");
    fields.replaceChildren();
    const mainKeys = ["ordinary_income","available_cash"];
    mainKeys.forEach(key => field(fields, current.tax, key));
    for (const [key, group] of Object.entries(current)) {
        const title = {tax:"Tax & contribution room", investment:"Investment assumptions", account_risk_scores:"Account risk ceilings"}[key];
        const d = section(fields, title);
        for (const [k, v] of Object.entries(group)) {
            if (key === "tax" && mainKeys.includes(k)) continue;
            if (k === "persona") {
                const p = section(d, "Persona inputs");
                Object.keys(v).forEach(name => field(p, v, name));
            } else field(d, group, k);
        }
    }
    byId("results").replaceChildren();
    byId("status").textContent = "Run this scenario to see contributions, tax and portfolio options.";
}
function table(parent, rows) {
    const t = node("table", undefined, parent);
    for (const [label, value] of rows) {
        const row = node("tr", undefined, t);
        node("th", label, row).scope = "row";
        node("td", value, row);
    }
}
function render(data, caseName) {
    const out = byId("results");
    out.replaceChildren();
    const s = data.summary, pipeline = s.full_pipeline;
    byId("status").textContent = caseName + " · " + s.with_investment_seeds.evaluated_count + " plans evaluated in the seeded search";
    const label = node("label", "View contribution plan", out);
    const select = node("select", undefined, label);
    for (const [key, name] of Object.entries(objectives)) select.add(new Option(name, key));
    select.value = pipeline.selected_plan;
    const card = node("div", undefined, out);
    function showPlan() {
        card.replaceChildren();
        const item = s.with_investment_seeds[select.value];
        node("h3", "Projected one-year gain", card);
        node("div", money.format(item.projected_gain_before_withdrawal_tax), card).className = "metric";
        table(card, [["Baseline tax", s.baseline_tax], ["Estimated tax", item.tax],
            ["Tax savings", item.tax_savings], ["Cash remaining", item.cash_remaining]]
            .map(([k,v]) => [k,money.format(v)]));
        node("h3","Contributions", card);
        table(card,Object.entries(item.action).filter(([k]) => k.endsWith("_contribution"))
            .map(([k,v]) => [labelFor(k.replace("_contribution","")),money.format(v)]));
        node("p","Prior capital losses used: " + money.format(item.action.prior_losses_used), card);
        const compare = section(card, "Compare a $500 contribution move");
        function accountSelect(label, selected) {
            const selectAccount = node("select", undefined, node("label",label,compare));
            for (const key of ["rrsp","fhsa","tfsa","resp","non_registered"])
                selectAccount.add(new Option(labelFor(key),key));
            selectAccount.value = selected;
            return selectAccount;
        }
        const source = accountSelect("Move from","rrsp");
        const target = accountSelect("Move to","tfsa");
        const test = node("button","Compare with this plan",compare);
        const feedback = node("p","",compare);
        feedback.setAttribute("role","status");
        test.onclick = async () => {
            test.disabled = true;
            try {
                const response = await fetch("/compare",{method:"POST",headers:{"Content-Type":"application/json"},
                    body:JSON.stringify({run:data.run,plan:select.value,source:source.value,target:target.value})});
                const diff = await response.json();
                if (!response.ok) throw new Error(diff.error || "Comparison failed.");
                feedback.textContent = "Change in tax: " + money.format(diff.tax) +
                    " · Change in projected gain: " + money.format(diff.gain);
            } catch (error) { feedback.textContent = error.message; }
            finally { test.disabled = false; }
        };
        const actions = section(card, "All plan decisions");
        table(actions,Object.entries(item.action).map(([k,v]) => [labelFor(k),v]));
    }
    select.onchange = showPlan;
    showPlan();
    node("h3","Holdings for the " + objectives[pipeline.selected_plan].toLowerCase() + " plan",out);
    node("p","Contribution scores use the case’s fixed returns. Holdings below use ETF history and the illustrative GIC rate.",out);
    if (!pipeline.account_asset_searches.length) node("p","No registered account was funded.",out);
    for (const a of pipeline.account_asset_searches) {
        const d = section(out,a.account_type + " · " + money.format(a.amount_invested));
        if (a.skip_reason) node("p",a.skip_reason,d);
        for (const p of a.pareto_options) {
            node("p",p.weights.filter(([,w]) => w > 0).map(([k,w]) => k + " " + Math.round(100*w) + "%").join(" · "),d);
            table(d,[["Median ending balance",money.format(p.median_ending_balance)],
                ["5th percentile",money.format(p.p5_ending_balance)]]);
        }
    }
    node("h3","Reports",out);
    for (const kind of ["summary","log"]) {
        const link = node("a","Download " + kind,out);
        link.href = "/runs/" + data.run + "/" + kind + ".json";
    }
}
byId("form").oninput = () => {
    if (byId("results").hasChildNodes()) {
        byId("results").replaceChildren();
        byId("status").textContent = "Inputs changed. Run again to update the results.";
    }
};
byId("form").onsubmit = async event => {
    event.preventDefault();
    const controls = byId("controls");
    controls.disabled = true;
    byId("results").replaceChildren();
    byId("status").textContent = "Running contribution and portfolio searches…";
    try {
        const response = await fetch("/run",{method:"POST", headers:{"Content-Type":"application/json"},
            body:JSON.stringify({case:current,plan:byId("plan").value})});
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || "Run failed.");
        render(data,names[byId("case").value]);
    } catch (error) {
        byId("status").textContent = error.message;
    } finally { controls.disabled = false; }
};
async function start() {
    examples = await (await fetch("/cases")).json();
    const select = byId("case");
    for (const key of Object.keys(examples)) select.add(new Option(names[key],key));
    select.onchange = loadCase;
    loadCase();
    byId("controls").disabled = false;
}
start().catch(error => { byId("status").textContent = "Could not load examples: " + error.message; });
