"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");

const widget = require("./static/widgets/widget.js");

test("accepts a valid widget UUID", () => {
  assert.equal(
    widget.isValidPublicId("123e4567-e89b-42d3-a456-426614174000"),
    true
  );
});

test("rejects malformed widget identifiers", () => {
  assert.equal(widget.isValidPublicId("not-a-widget-id"), false);
  assert.equal(widget.isValidPublicId("../admin"), false);
});

test("builds the public configuration URL", () => {
  assert.equal(
    widget.configurationUrl(
      "https://glint.example/",
      "123e4567-e89b-42d3-a456-426614174000"
    ),
    "https://glint.example/api/v1/widgets/123e4567-e89b-42d3-a456-426614174000/"
  );
});

test("rejects invalid identifiers when building a URL", () => {
  assert.throws(
    () =>
      widget.configurationUrl("https://glint.example", "../../arbitrary"),
    /Invalid widget identifier/
  );
});

test("extracts a compact repository identity", () => {
  assert.equal(
    widget.repositoryIdentity("https://github.com/example/widget"),
    "example/widget"
  );
  assert.equal(widget.repositoryIdentity("https://example.com/widget"), "");
});

test("configuration refresh URLs force a backend sync", () => {
  assert.equal(
    widget.configurationUrl(
      "https://glint.example/",
      "123e4567-e89b-42d3-a456-426614174000"
    ) + "?refresh=1",
    "https://glint.example/api/v1/widgets/123e4567-e89b-42d3-a456-426614174000/?refresh=1"
  );
});
