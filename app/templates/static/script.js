document.getElementById("generateForm").addEventListener("submit", async function(e) {
    e.preventDefault();

    const formData = new FormData(e.target);

    const response = await fetch("/generate", {
        method: "POST",
        body: formData
    });

    const data = await response.json();
    const container = document.getElementById("results");
    container.innerHTML = ""; 

    data.forEach(outfit => {
        const div = document.createElement("div");
        div.className = "outfit";

        div.innerHTML = `
            <h3>${outfit.title}</h3>
            <p><strong>Vibe:</strong> ${outfit.vibe}</p>
            <p><strong>Items Used:</strong> ${outfit.items.join(", ")}</p>

            <div class="links">
                <strong>Pinterest Inspo:</strong>
                ${outfit.links.map(link => `<a href="${link}" target="_blank">${link}</a>`).join("")}
            </div>
        `;

        container.appendChild(div);
    });
});
