// Remembers this device's tokens and alerts the student when their turn arrives.
(function () {
    const KEY = "inq_tickets";
    const NAMES = { dean: "Dean Office", printing: "Printing Shop", cafe: "Campus Café" };
    const BUTTONS = { dean: ".join-button", printing: ".submit-btn", cafe: ".place-order" };
    const page = Object.keys(NAMES).find(s => location.pathname.includes(s));

    const load = () => { try { return JSON.parse(localStorage.getItem(KEY)) || {}; } catch (e) { return {}; } };
    const save = t => { try { localStorage.setItem(KEY, JSON.stringify(t)); } catch (e) {} };
    const make = (tag, text, css) => {
        const el = document.createElement(tag);
        el.textContent = text;
        el.style.cssText = css || "";
        return el;
    };
    const buttonCss = "margin-top:12px;padding:10px 18px;border:0;border-radius:10px;background:#7137d9;color:#fff;font-weight:700;cursor:pointer";

    // Save the token whenever any page successfully joins a queue
    const realFetch = window.fetch.bind(window);
    window.fetch = async function (url, options) {
        const res = await realFetch(url, options);
        const match = String(url).match(/\/(dean\/token|printing\/token|cafe\/order)$/);
        if (match && res.ok) {
            const d = await res.clone().json();
            const tickets = load();
            tickets[d.service_id] = {
                id: d.id, number: d.token_number, code: d.cancel_code, createdAt: d.created_at,
                due: Date.now() + (d.estimated_wait_minutes || 0) * 60000,
                time: d.estimated_time, ahead: d.people_ahead, alerted: false,
            };
            save(tickets);
            render();
        }
        return res;
    };

    function render() {
        document.getElementById("inq-tickets")?.remove();
        const tickets = load();
        const box = make("div", "", "position:fixed;left:12px;right:12px;bottom:12px;max-width:420px;margin:auto;z-index:1000;display:grid;gap:8px");
        box.id = "inq-tickets";
        for (const [service, t] of Object.entries(tickets)) {
            if (page && service !== page) continue;
            const card = make("div", "", "background:#fff;color:#1c1430;border:2px solid #7137d9;border-radius:14px;padding:12px 16px;box-shadow:0 8px 24px #0003");
            card.append(
                make("strong", `${NAMES[service]} · Your token ${t.number}`),
                make("div", `${t.ahead} ahead · ${t.time}`)
            );
            if (t.status !== "serving") {
                const forget = make("button", "Remove token", "margin-top:6px;border:0;background:none;color:#7137d9;cursor:pointer;padding:0;text-decoration:underline");
                forget.onclick = () => cancel(service, t, forget);
                card.append(forget);
            }
            box.append(card);
        }
        document.body.append(box);
        const button = page && document.querySelector(BUTTONS[page]);
        if (button) {
            const has = Boolean(tickets[page]);
            // Delay so the page's own "button.disabled = false" runs first
            setTimeout(() => { button.disabled = has; button.style.opacity = has ? "0.5" : ""; }, 100);
        }
    }

    async function cancel(service, t, button) {
        const question = t.code
            ? `Cancel token ${t.number}? You will lose your place.`
            : `Token ${t.number} can only be hidden on this device. Tell the staff you are leaving. Hide it?`;
        if (!confirm(question)) return;
        button.disabled = true;
        if (t.code) {
            try {
                const res = await realFetch(`${window.INQ_API}/tokens/${t.number}/cancel`, {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ code: t.code }),
                });
                if (!res.ok) {
                    alert((await res.json()).detail || "Could not cancel. Please try again.");
                    return check();
                }
            } catch (e) {
                button.disabled = false;
                return alert("Could not reach the server. Your token was not cancelled.");
            }
        }
        const all = load(); delete all[service]; save(all); render();
    }

    function popup(service, t) {
        const shade = make("div", "", "position:fixed;inset:0;background:#000a;z-index:2000;display:flex;align-items:center;justify-content:center;padding:20px");
        const card = make("div", "", "background:#fff;color:#1c1430;border-radius:18px;padding:28px;text-align:center;max-width:340px");
        card.setAttribute("role", "alertdialog");
        const ok = make("button", "Got it", buttonCss);
        ok.onclick = () => shade.remove();
        card.append(make("h2", "It's time! 🔔", "margin:0 0 8px"),
            make("p", `Token ${t.number}: go to the ${NAMES[service]} now.`, "margin:0"), ok);
        shade.append(card);
        document.body.append(shade);
        navigator.vibrate?.(300);
    }

    async function check() {
        for (const [service, t] of Object.entries(load())) {
            let serving = false, gone = false;
            try {
                const res = await realFetch(`${window.INQ_API}/tokens/${t.number}`);
                if (res.status === 404) gone = true;
                else if (res.ok) {
                    const d = await res.json();
                    // Numbers restart daily, so make sure this is still the same ticket
                    gone = d.id !== t.id || d.created_at !== t.createdAt || ["completed", "cancelled"].includes(d.status);
                    serving = d.status === "serving";
                    if (!gone) {
                        t.ahead = d.people_ahead;
                        t.status = d.status;
                        // The queue moved: bring the time forward, never push it back
                        const due = Date.now() + (d.estimated_wait_minutes ?? Infinity) * 60000;
                        if (due < t.due - 30000) { t.due = due; t.time = d.estimated_time; }
                    }
                }
            } catch (e) {}
            const all = load();
            if (all[service]?.id !== t.id) continue;
            if (gone) delete all[service];
            else {
                if (!t.alerted && (serving || Date.now() >= t.due)) { t.alerted = true; popup(service, t); }
                all[service] = t;
            }
            save(all);
        }
        render();
    }

    check();
    setInterval(check, 10000);
})();
