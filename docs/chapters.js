"use strict";

const film = document.querySelector("#film");
const chapters = Array.from(document.querySelectorAll("#chapters button"));
const playback = document.querySelector("#playback");

function highlight(t) {
  const selected = chapters.filter(b => Number(b.dataset.time) <= t).pop();
  chapters.forEach(b => {
    if (b === selected) b.setAttribute("aria-current", "time");
    else b.removeAttribute("aria-current");
  });
}

function seekTo(seconds, play) {
  if (film.error) {
    playback.hidden = false;
    return;
  }
  const seek = () => {
    film.currentTime = seconds;
    highlight(seconds);
  };
  if (film.readyState) seek();
  else {
    film.addEventListener("loadedmetadata", seek, {once:true});
    if (!play) film.load();
  }
  if (play) {
    const rect = film.getBoundingClientRect();
    if (rect.top < 0 || rect.bottom > window.innerHeight) film.scrollIntoView({block:"center"});
    film.play().catch(() => { if (film.error) playback.hidden = false; });
  }
}

film.addEventListener("error", () => { playback.hidden = false; });
film.addEventListener("timeupdate", () => highlight(film.currentTime));
chapters.forEach(btn => btn.addEventListener("click", () => seekTo(Number(btn.dataset.time), true)));
const at = Number(new URLSearchParams(location.search).get("t"));
highlight(0);
if (Number.isFinite(at) && at > 0 && at < Number(film.dataset.limit || 202.5)) seekTo(at, false);
