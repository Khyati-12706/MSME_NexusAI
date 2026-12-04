import type { BusinessRegisterPayload } from "../types";

export interface BusinessFormState {
  business_name: string;
  owner_name: string;
  email: string;
  phone: string;
  registration_type: string;
  udyam_number: string;
  industry: string;
  category: string;
  business_size: string;
  location: string;
  state: string;
  district: string;
  products_text: string;
  services_text: string;
  production_capacity: string;
  machinery_text: string;
  raw_materials_text: string;
  description: string;
}

export function splitCommaValues(raw: string): string[] {
  return raw
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);
}

export function toBusinessPayload(
  form: BusinessFormState
): BusinessRegisterPayload {
  return {
    business_name: form.business_name.trim(),
    owner_name: form.owner_name.trim(),
    email: form.email.trim(),
    phone: form.phone.trim(),
    registration_type: form.registration_type,
    udyam_number: form.udyam_number.trim() || null,
    industry: form.industry.trim(),
    category: form.category.trim(),
    business_size: form.business_size,
    location: form.location.trim(),
    state: form.state.trim(),
    district: form.district.trim(),
    description: form.description.trim(),
    capabilities: {
      products: splitCommaValues(form.products_text),
      services: splitCommaValues(form.services_text),
      production_capacity: form.production_capacity.trim(),
      machinery: splitCommaValues(form.machinery_text),
      raw_materials: splitCommaValues(form.raw_materials_text),
    },
  };
}

interface BusinessFormFieldsProps {
  form: BusinessFormState;
  onChange: (field: keyof BusinessFormState, value: string) => void;
}

const INPUT_CLASS =
  "mt-1 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 placeholder-slate-400 focus:border-blue-900 focus:outline-none focus:ring-1 focus:ring-blue-900";
const LABEL_CLASS = "block text-sm font-medium text-slate-700";

export function BusinessFormFields({
  form,
  onChange,
}: BusinessFormFieldsProps) {
  return (
    <div className="space-y-8">
      {/* Section 1: Business Information */}
      <section className="rounded-xl border border-slate-200 bg-white p-6">
        <h2 className="text-base font-semibold text-slate-900">
          1. Business Information
        </h2>
        <p className="mt-1 text-sm text-slate-500">
          Basic legal and contact identity used across all MSME Nexus AI services.
        </p>

        <div className="mt-5 grid gap-4 sm:grid-cols-2">
          <div>
            <label className={LABEL_CLASS}>Business Name *</label>
            <input
              type="text"
              required
              value={form.business_name}
              onChange={(e) => onChange("business_name", e.target.value)}
              placeholder="e.g., Bharat Precision Components Pvt. Ltd."
              className={INPUT_CLASS}
            />
          </div>

          <div>
            <label className={LABEL_CLASS}>Owner / Founder Name *</label>
            <input
              type="text"
              required
              value={form.owner_name}
              onChange={(e) => onChange("owner_name", e.target.value)}
              placeholder="e.g., Rajesh Kulkarni"
              className={INPUT_CLASS}
            />
          </div>

          <div>
            <label className={LABEL_CLASS}>Business Email *</label>
            <input
              type="email"
              required
              value={form.email}
              onChange={(e) => onChange("email", e.target.value)}
              placeholder="contact@company.in"
              className={INPUT_CLASS}
            />
          </div>

          <div>
            <label className={LABEL_CLASS}>Phone Number *</label>
            <input
              type="tel"
              required
              value={form.phone}
              onChange={(e) => onChange("phone", e.target.value)}
              placeholder="+91 98XXXXXXXX"
              className={INPUT_CLASS}
            />
          </div>

          <div>
            <label className={LABEL_CLASS}>Business Registration Type *</label>
            <select
              required
              value={form.registration_type}
              onChange={(e) => onChange("registration_type", e.target.value)}
              className={INPUT_CLASS}
            >
              <option value="Sole Proprietorship">Sole Proprietorship</option>
              <option value="Partnership Firm">Partnership Firm</option>
              <option value="LLP">Limited Liability Partnership (LLP)</option>
              <option value="Private Limited">Private Limited Company</option>
              <option value="One Person Company">One Person Company (OPC)</option>
            </select>
          </div>

          <div>
            <label className={LABEL_CLASS}>
              Udyam Registration Number (Optional)
            </label>
            <input
              type="text"
              value={form.udyam_number}
              onChange={(e) => onChange("udyam_number", e.target.value)}
              placeholder="UDYAM-MH-01-0012345"
              className={INPUT_CLASS}
            />
          </div>
        </div>
      </section>

      {/* Section 2: Business Classification */}
      <section className="rounded-xl border border-slate-200 bg-white p-6">
        <h2 className="text-base font-semibold text-slate-900">
          2. Business Classification & Location
        </h2>
        <p className="mt-1 text-sm text-slate-500">
          Used for matching relevant government tenders, schemes, and regional B2B partners.
        </p>

        <div className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <div>
            <label className={LABEL_CLASS}>Industry *</label>
            <input
              type="text"
              required
              value={form.industry}
              onChange={(e) => onChange("industry", e.target.value)}
              placeholder="e.g., Auto Components, Textiles, Food Processing"
              className={INPUT_CLASS}
            />
          </div>

          <div>
            <label className={LABEL_CLASS}>Business Category *</label>
            <select
              required
              value={form.category}
              onChange={(e) => onChange("category", e.target.value)}
              className={INPUT_CLASS}
            >
              <option value="Manufacturing">Manufacturing</option>
              <option value="Services">Services</option>
              <option value="Manufacturing & Services">
                Manufacturing & Services
              </option>
              <option value="Trading / Distribution">
                Trading / Distribution
              </option>
            </select>
          </div>

          <div>
            <label className={LABEL_CLASS}>Business Size *</label>
            <select
              required
              value={form.business_size}
              onChange={(e) => onChange("business_size", e.target.value)}
              className={INPUT_CLASS}
            >
              <option value="Micro">Micro Enterprise</option>
              <option value="Small">Small Enterprise</option>
              <option value="Medium">Medium Enterprise</option>
            </select>
          </div>

          <div>
            <label className={LABEL_CLASS}>City / Industrial Area *</label>
            <input
              type="text"
              required
              value={form.location}
              onChange={(e) => onChange("location", e.target.value)}
              placeholder="e.g., Pimpri-Chinchwad MIDC"
              className={INPUT_CLASS}
            />
          </div>

          <div>
            <label className={LABEL_CLASS}>State *</label>
            <input
              type="text"
              required
              value={form.state}
              onChange={(e) => onChange("state", e.target.value)}
              placeholder="e.g., Maharashtra"
              className={INPUT_CLASS}
            />
          </div>

          <div>
            <label className={LABEL_CLASS}>District *</label>
            <input
              type="text"
              required
              value={form.district}
              onChange={(e) => onChange("district", e.target.value)}
              placeholder="e.g., Pune"
              className={INPUT_CLASS}
            />
          </div>
        </div>
      </section>

      {/* Section 3: Business Capabilities */}
      <section className="rounded-xl border border-slate-200 bg-white p-6">
        <h2 className="text-base font-semibold text-slate-900">
          3. Business Capabilities
        </h2>
        <p className="mt-1 text-sm text-slate-500">
          Enter comma-separated values for products, services, machinery, and raw materials.
        </p>

        <div className="mt-5 grid gap-4 sm:grid-cols-2">
          <div>
            <label className={LABEL_CLASS}>Products Manufactured</label>
            <input
              type="text"
              value={form.products_text}
              onChange={(e) => onChange("products_text", e.target.value)}
              placeholder="e.g., CNC Turned Shafts, Hydraulic Flanges"
              className={INPUT_CLASS}
            />
          </div>

          <div>
            <label className={LABEL_CLASS}>Services Offered</label>
            <input
              type="text"
              value={form.services_text}
              onChange={(e) => onChange("services_text", e.target.value)}
              placeholder="e.g., Precision Machining, Surface Heat Treatment"
              className={INPUT_CLASS}
            />
          </div>

          <div>
            <label className={LABEL_CLASS}>Production Capacity</label>
            <input
              type="text"
              value={form.production_capacity}
              onChange={(e) => onChange("production_capacity", e.target.value)}
              placeholder="e.g., 25,000 units/month"
              className={INPUT_CLASS}
            />
          </div>

          <div>
            <label className={LABEL_CLASS}>Machinery & Resources</label>
            <input
              type="text"
              value={form.machinery_text}
              onChange={(e) => onChange("machinery_text", e.target.value)}
              placeholder="e.g., 5-Axis CNC Lathe, VMC Milling Center"
              className={INPUT_CLASS}
            />
          </div>

          <div className="sm:col-span-2">
            <label className={LABEL_CLASS}>Raw Materials Required</label>
            <input
              type="text"
              value={form.raw_materials_text}
              onChange={(e) => onChange("raw_materials_text", e.target.value)}
              placeholder="e.g., Stainless Steel 316 Rods, Brass Billets, Industrial Coolant"
              className={INPUT_CLASS}
            />
          </div>

          <div className="sm:col-span-2">
            <label className={LABEL_CLASS}>Description of the Business</label>
            <textarea
              rows={3}
              value={form.description}
              onChange={(e) => onChange("description", e.target.value)}
              placeholder="Briefly describe your enterprise, quality certifications (e.g., ISO 9001), and target customers."
              className={INPUT_CLASS}
            />
          </div>
        </div>
      </section>
    </div>
  );
}

