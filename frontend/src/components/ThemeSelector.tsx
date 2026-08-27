import type { ThemePreference } from "../theme";

interface ThemeSelectorProps {
  preference: ThemePreference;
  onChange: (preference: ThemePreference) => void;
}

const OPTIONS: ReadonlyArray<{
  value: ThemePreference;
  label: string;
}> = [
  { value: "light", label: "Light" },
  { value: "dark", label: "Dark" },
  { value: "system", label: "System" },
];

export function ThemeSelector({ preference, onChange }: ThemeSelectorProps) {
  return (
    <fieldset className="theme-selector">
      <legend className="visually-hidden">Appearance</legend>
      <div className="theme-selector__options">
        {OPTIONS.map((option) => (
          <label className="theme-selector__option" key={option.value}>
            <input
              checked={preference === option.value}
              className="theme-selector__input"
              name="theme"
              onChange={() => onChange(option.value)}
              type="radio"
              value={option.value}
            />
            <span>{option.label}</span>
          </label>
        ))}
      </div>
    </fieldset>
  );
}
