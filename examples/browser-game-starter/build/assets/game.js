"use strict";

const buttons = Array.from(document.querySelectorAll("[data-switch]"));
const statusText = document.getElementById("status");
const restart = document.getElementById("reset");
const lamps = [false, false, false, false, false];
let moves = 0;

function render() {
  const lit = lamps.filter(Boolean).length;
  const won = lit === lamps.length;
  const ended = won || moves === 10;
  buttons.forEach((button, i) => {
    button.textContent = "Switch " + (i + 1) + " — " + (lamps[i] ? "lit" : "dark");
    button.disabled = ended;
  });
  statusText.textContent = lit + "/5 lit; " + moves + "/10 moves."
    + (won ? " You win!" : ended ? " No moves left. Restart to try again." : "");
}

buttons.forEach((button, i) => {
  button.addEventListener("click", () => {
    if (moves >= 10 || lamps.every(Boolean)) return;
    for (let n = Math.max(0, i - 1); n <= Math.min(4, i + 1); n++) {
      lamps[n] = !lamps[n];
    }
    moves++;
    render();
    if (button.disabled) restart.focus();
  });
});
restart.addEventListener("click", () => {
  lamps.fill(false);
  moves = 0;
  render();
  buttons[0].focus();
});
render();
