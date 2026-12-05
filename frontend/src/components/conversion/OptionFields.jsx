export default function OptionFields({ schema, values, onChange, idPrefix }) {
  if (!schema || schema.length === 0) {
    return null;
  }

  return (
    <div className="options-grid">
      {schema.map((field) => {
        const fieldId = `${idPrefix}-${field.name}`;
        const value = values[field.name] ?? field.default;

        if (field.type === "boolean") {
          return (
            <div className="field" key={field.name}>
              <label className="checkbox-row" htmlFor={fieldId}>
                <input
                  id={fieldId}
                  type="checkbox"
                  checked={Boolean(value)}
                  onChange={(e) => onChange(field.name, e.target.checked)}
                />
                <span>{field.label}</span>
              </label>
              {field.help && <span className="field-help">{field.help}</span>}
            </div>
          );
        }

        if (field.type === "enum") {
          return (
            <div className="field" key={field.name}>
              <label htmlFor={fieldId}>{field.label}</label>
              <select
                id={fieldId}
                value={String(value)}
                onChange={(e) => onChange(field.name, e.target.value)}
              >
                {(field.choices || []).map((choice) => (
                  <option key={choice} value={choice}>
                    {choice}
                  </option>
                ))}
              </select>
              {field.help && <span className="field-help">{field.help}</span>}
            </div>
          );
        }

        if (field.type === "integer" || field.type === "number") {
          return (
            <div className="field" key={field.name}>
              <label htmlFor={fieldId}>{field.label}</label>
              <input
                id={fieldId}
                type="number"
                value={value ?? ""}
                min={field.minimum}
                max={field.maximum}
                step={field.type === "integer" ? 1 : "any"}
                onChange={(e) => {
                  const raw = e.target.value;
                  if (raw === "") return;
                  const parsed = field.type === "integer" ? parseInt(raw, 10) : parseFloat(raw);
                  if (!Number.isNaN(parsed)) {
                    onChange(field.name, parsed);
                  }
                }}
              />
              {field.help && <span className="field-help">{field.help}</span>}
            </div>
          );
        }

        if (field.type === "color") {
          return (
            <div className="field" key={field.name}>
              <label htmlFor={fieldId}>{field.label}</label>
              <div style={{ display: "flex", gap: "8px", alignItems: "center" }}>
                <input
                  id={fieldId}
                  type="color"
                  value={/^#[0-9A-Fa-f]{6}$/.test(String(value)) ? String(value) : "#FFFFFF"}
                  onChange={(e) => onChange(field.name, e.target.value.toUpperCase())}
                />
                <span className="note-text">{String(value)}</span>
              </div>
              {field.help && <span className="field-help">{field.help}</span>}
            </div>
          );
        }

        const isPassword = field.name === "password";
        return (
          <div className="field" key={field.name}>
            <label htmlFor={fieldId}>{field.label}</label>
            <input
              id={fieldId}
              type={isPassword ? "password" : "text"}
              value={String(value ?? "")}
              autoComplete="off"
              onChange={(e) => onChange(field.name, e.target.value)}
            />
            {field.help && <span className="field-help">{field.help}</span>}
          </div>
        );
      })}
    </div>
  );
}
