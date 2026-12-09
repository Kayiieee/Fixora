const logoutDialog = document.getElementById("logout-dialog");
const logoutButton = document.querySelector('[aria-controls="logout-dialog"]');

logoutButton.addEventListener("click", () => logoutDialog.showModal());
