// Engine worker: keeps the search off the UI thread (the browser's "thread").
import { fromFen } from "./chess.js";
import { chooseMove } from "./ai.js";

self.onmessage = (ev) => {
  const { fen, level, searchId } = ev.data;
  let move = null, stats = null;
  try {
    const result = chooseMove(fromFen(fen), level);
    move = result.move;
    stats = result.stats;
  } catch (err) {
    self.postMessage({ move: null, searchId, error: String(err) });
    return;
  }
  self.postMessage({ move, searchId, stats });
};
