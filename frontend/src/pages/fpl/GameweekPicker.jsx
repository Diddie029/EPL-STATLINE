export function GameweekPicker({ gameweeks, value, onChange }) {
  if (!gameweeks.length) return null;
  return (
    <label className="fpl-gameweek-picker">
      Gameweek
      <select value={value} onChange={(event) => onChange(event.target.value)}>
        {gameweeks.map((gameweek) => (
          <option key={gameweek.id} value={gameweek.gameweek}>
            Gameweek {gameweek.gameweek}{gameweek.finished ? " · Finished" : gameweek.is_current ? " · Current" : ""}
          </option>
        ))}
      </select>
    </label>
  );
}
