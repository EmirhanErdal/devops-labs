async function getJSON(path) {
    const resp = await fetch(path);
    if (!resp.ok) throw new Error(resp.status);
    return resp.json();
}

async function load() {
    const status = document.getElementById("status");
    try {
        const health = await getJSON("/api/health");
        status.textContent = `ok (version ${health.version}, served by ${health.host})`;
        status.className = "ok";
    } catch (err) {
        status.textContent = `unreachable (${err.message})`;
        status.className = "down";
        return;
    }

    const body = document.getElementById("users");
    const { data } = await getJSON("/api/users");
    body.replaceChildren(...data.map((u) => {
        const tr = document.createElement("tr");
        for (const value of [u.name, u.age, u.city]) {
            const td = document.createElement("td");
            td.textContent = value;
            tr.appendChild(td);
        }
        return tr;
    }));
}

load();
