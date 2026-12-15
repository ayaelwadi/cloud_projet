const liste = document.getElementById("liste");
const message = document.getElementById("message");
const titre = document.getElementById("titre");

async function appeler(url, options) {
  const reponse = await fetch(url, options);
  if (!reponse.ok) {
    const corps = await reponse.json().catch(() => ({}));
    throw new Error(corps.error || "Erreur du serveur.");
  }
  return reponse.status === 204 ? null : reponse.json();
}

async function executer(action) {
  message.textContent = "";
  try {
    await action();
  } catch (erreur) {
    message.textContent = erreur.message;
  }
}

async function afficher() {
  const taches = await appeler("/api/tasks");
  liste.replaceChildren(
    ...taches.map((tache) => {
      const element = document.createElement("li");
      const texte = document.createElement("span");
      // textContent (et non innerHTML) protège contre les failles XSS.
      texte.textContent = tache.title;
      const bouton = document.createElement("button");
      bouton.textContent = "Supprimer";
      bouton.addEventListener("click", () =>
        executer(async () => {
          await appeler(`/api/tasks/${tache.id}`, { method: "DELETE" });
          await afficher();
        })
      );
      element.append(texte, bouton);
      return element;
    })
  );
}

document.getElementById("formulaire").addEventListener("submit", (evenement) => {
  evenement.preventDefault();
  executer(async () => {
    await appeler("/api/tasks", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title: titre.value }),
    });
    titre.value = "";
    await afficher();
  });
});

executer(afficher);
