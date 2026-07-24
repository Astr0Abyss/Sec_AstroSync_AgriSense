import {
  FARM_UNITS,
  SEASON_OPTIONS,
  SOIL_TYPES,
  WATER_OPTIONS,
  type AccountProfileInput,
} from "@/lib/account-api";

export function ProfileFields({
  initial,
}: Readonly<{ initial?: AccountProfileInput }>) {
  return (
    <div className="account-form__grid">
      <label>
        Full name
        <input name="display_name" defaultValue={initial?.display_name} required />
      </label>
      <label className="account-form__wide">
        Farm location (upazila and district)
        <input
          name="location"
          defaultValue={initial?.location}
          placeholder="Mithapukur, Rangpur"
          required
        />
      </label>
      <label>
        Farm size
        <input
          name="farm_size_value"
          defaultValue={initial?.farm_size_value}
          type="number"
          min="0.0001"
          step="0.0001"
          required
        />
      </label>
      <label>
        Farm-size unit
        <select name="farm_size_unit" defaultValue={initial?.farm_size_unit || "acre"}>
          {FARM_UNITS.map((value) => (
            <option key={value} value={value}>{value}</option>
          ))}
        </select>
      </label>
      <label>
        Soil type
        <select name="soil_type" defaultValue={initial?.soil_type || "loam"}>
          {SOIL_TYPES.map((value) => (
            <option key={value} value={value}>{value}</option>
          ))}
        </select>
      </label>
      <label>
        Water availability
        <select
          name="water_availability"
          defaultValue={initial?.water_availability || "moderate"}
        >
          {WATER_OPTIONS.map((value) => (
            <option key={value} value={value}>{value}</option>
          ))}
        </select>
      </label>
      <label>
        Budget (BDT)
        <input
          name="budget_bdt"
          defaultValue={initial?.budget_bdt}
          type="number"
          min="0"
          step="0.01"
          required
        />
      </label>
      <label>
        Target season
        <select name="target_season" defaultValue={initial?.target_season || "Rabi"}>
          {SEASON_OPTIONS.map((value) => (
            <option key={value} value={value}>{value}</option>
          ))}
        </select>
      </label>
      <input name="preferred_language" type="hidden" value="en" />
    </div>
  );
}

export function profileInputFromForm(form: HTMLFormElement): AccountProfileInput {
  const data = new FormData(form);
  return {
    display_name: String(data.get("display_name") || ""),
    preferred_language: "en",
    location: String(data.get("location") || ""),
    farm_size_value: String(data.get("farm_size_value") || ""),
    farm_size_unit: String(data.get("farm_size_unit")) as AccountProfileInput["farm_size_unit"],
    soil_type: String(data.get("soil_type")) as AccountProfileInput["soil_type"],
    water_availability: String(
      data.get("water_availability"),
    ) as AccountProfileInput["water_availability"],
    budget_bdt: String(data.get("budget_bdt") || ""),
    target_season: String(data.get("target_season")) as AccountProfileInput["target_season"],
  };
}
