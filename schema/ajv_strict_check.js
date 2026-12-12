// Compiles draft/robotraconteur.schema.json and the generated schema of
// schema/tests/generated with Ajv in strict mode, and checks
// the cases in schema/tests/*.json with it. Exits with 0 if all pass.
//
//     npm install --prefix schema
//     node schema/ajv_strict_check.js
//
// Exits with 2, without checking anything, if Ajv is not installed.

"use strict";
const fs = require("fs");
const path = require("path");

let Ajv2020;
try {
    Ajv2020 = require("ajv/dist/2020").default;
} catch (e) {
    console.error("ajv is not installed: run npm install --prefix schema");
    process.exit(2);
}

const schemaPath = path.join(__dirname, "..", "draft", "robotraconteur.schema.json");
const schema = JSON.parse(fs.readFileSync(schemaPath, "utf8"));

// Strict mode throws on the first problem, and warnings go to the logger
const warnings = [];
const logger = { log() {}, warn: (m) => warnings.push(String(m)), error: (m) => warnings.push(String(m)) };
const ajv = new Ajv2020({ strict: true, logger });
try {
    ajv.addSchema(schema);
    ajv.getSchema(schema.$id);
} catch (e) {
    console.error("Ajv strict mode rejects the schema: " + e.message);
    process.exit(1);
}
if (warnings.length) {
    console.error("Ajv strict mode warnings:\n" + warnings.join("\n"));
    process.exit(1);
}

const validators = {};
function validator(def) {
    const key = def || "";
    if (!(key in validators)) {
        validators[key] = def ? ajv.compile({ $ref: schema.$id + "#/$defs/" + def }) : ajv.getSchema(schema.$id);
    }
    return validators[key];
}

const testDir = path.join(__dirname, "tests");
let count = 0;
let failed = 0;
for (const file of fs.readdirSync(testDir).filter((f) => f.endsWith(".json")).sort()) {
    for (const group of JSON.parse(fs.readFileSync(path.join(testDir, file), "utf8"))) {
        for (const test of group.tests) {
            count++;
            if (validator(group.def)(test.data) !== test.valid) {
                failed++;
                console.error(`${file}: ${group.description}: ${test.description}: expected valid=${test.valid}`);
            }
        }
    }
}
// Documents nested 32 deep, the depth that "JSON Schema" in
// draft/json_encoding.md says the tests check, with a valid and an invalid
// innermost value. Validators recurse for each level, and may run out of stack.
const VALIDATED_DEPTH = 32;
const nested = {
    varvalue(leaf) {
        let doc = { $type: "double", $value: leaf };
        for (let i = 0; i < VALIDATED_DEPTH; i++) doc = { $type: "varvalue{list}", $value: [doc] };
        return doc;
    },
    element(leaf) {
        let element = { ElementType: 1, ElementName: "x", Data: [leaf] };
        for (let i = 0; i < VALIDATED_DEPTH; i++) element = { ElementType: 102, ElementName: "x", Data: [element] };
        return { $type: "$messageelement", $value: element };
    },
};
for (const [name, make] of Object.entries(nested)) {
    for (const [leaf, expected] of [[1.5, true], ["x", false]]) {
        count++;
        let result;
        try {
            result = validator(undefined)(make(leaf));
        } catch (e) {
            result = e.message;
        }
        if (result !== expected) {
            failed++;
            console.error(`${name} nested ${VALIDATED_DEPTH} deep with ${JSON.stringify(leaf)}: expected ${expected}, got ${result}`);
        }
    }
}

// The generated schema in schema/tests/generated, with its document
const generatedDir = path.join(testDir, "generated");
for (const file of fs.readdirSync(generatedDir).filter((f) => f.endsWith(".schema.json")).sort()) {
    count++;
    try {
        const validate = ajv.compile(JSON.parse(fs.readFileSync(path.join(generatedDir, file), "utf8")));
        const doc = JSON.parse(fs.readFileSync(path.join(generatedDir, "reading.json"), "utf8"));
        if (!validate(doc)) {
            failed++;
            console.error(`${file}: rejects reading.json: ${ajv.errorsText(validate.errors)}`);
        }
    } catch (e) {
        failed++;
        console.error(`${file}: Ajv strict mode rejects the schema: ${e.message}`);
    }
}
if (warnings.length) {
    console.error("Ajv strict mode warnings:\n" + warnings.join("\n"));
    process.exit(1);
}
console.log(`${count} cases, ${failed} failed`);
process.exit(failed ? 1 : 0);
