#!/usr/bin/env node
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import {pathToFileURL} from 'node:url';

const {Client, StreamableHTTPClientTransport} = await import(pathToFileURL(process.env.MCP_CLIENT_ENTRY));
const client = new Client({name: 'settlement-reviewer', version: '1.0.0'}, {capabilities: {}});
const address = process.env.SETTLEMENT_URL;
const requestInit = {headers: {Authorization: 'Bearer ' + process.env.SETTLEMENT_TEST_KEY}};
const transcript = [];
const call = async args => {
  const response = await client.callTool({name:'reconcile_settlement', arguments:args});
  transcript.push({arguments:args, response});
  return response;
};
try {
  await client.connect(new StreamableHTTPClientTransport(new URL(address + '/mcp'), {requestInit}));
  const catalog = await client.listTools();
  const tool = catalog.tools.find(x => x.name === 'reconcile_settlement');
  assert.equal(tool._meta.ui.resourceUri, 'ui://settlement-check/report.html');
  const contents = await client.readResource({uri:tool._meta.ui.resourceUri});
  assert.match(contents.contents[0].text, /Compare payments/);
  const first = await call({});
  assert.ok(!first.isError);
  const sample = first.structuredContent;
  assert.equal(sample.status, 'needs_review');
  assert.deepEqual([sample.ledger_total_cents, sample.settlement_total_cents, sample.difference_cents, sample.matched_count], [22750,20600,-2150,2]);
  assert.deepEqual(sample.exceptions.map(row => [row.reference,row.kind,row.difference_cents]), [
    ['INV-402','amount_mismatch',-450], ['INV-403','missing_from_settlement',-3500], ['INV-405','unexpected_in_settlement',1800]]);
  await fs.writeFile(process.env.SETTLEMENT_FIRST, String(Date.now()));
  const balanced = 'reference,amount\nP-12,9.99\nR-2,-1.23';
  const duplicate = {ledger_csv:balanced+'\nP-12,9.99', settlement_csv:balanced};
  let errorText;
  try {
    const bad = await call(duplicate);
    assert.equal(bad.isError,true);
    errorText = JSON.stringify(bad.content);
  } catch (error) {
    errorText = error.message;
  }
  assert.match(errorText,/Ledger line 4: duplicate reference/);
  transcript.push({arguments:duplicate, rejected:errorText});
  const fixed = await call({ledger_csv:balanced, settlement_csv:balanced});
  assert.ok(!fixed.isError);
  assert.equal(fixed.structuredContent.matched_count,2);
  assert.equal(fixed.structuredContent.ledger_total_cents,876);
  assert.deepEqual(fixed.structuredContent.exceptions,[]);
  assert.equal(fixed.structuredContent.status,'balanced');
  const denied = await fetch(address+'/api/actions/settlement-check/reconcile-settlement/run', {
    method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});
  assert.ok([401,403].includes(denied.status),String(denied.status));
  await fs.writeFile(process.env.SETTLEMENT_TRANSCRIPT, JSON.stringify({
    client:'@modelcontextprotocol/client 2.0.0', tool, resourceMime:contents.contents[0].mimeType,
    unauthenticatedStatus:denied.status, calls:transcript},null,2)+'\n');
} finally {
  await client.close();
}
