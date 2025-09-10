//  @ts-check

/** @type {import('prettier').Config} */
const config = {
  singleQuote: false,
  trailingComma: "all",
  semi: false,
  tabWidth: 2,
  printWidth: 120,
  plugins: ["prettier-plugin-tailwindcss"],
  tailwindFunctions: ["tv"],
}

export default config
