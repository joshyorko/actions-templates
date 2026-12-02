# Workflow Producer-Consumer Template

This template demonstrates the producer-consumer workflow pattern using the `actions-work-items` package.

## Overview

The producer-consumer pattern is useful for:
- Processing batches of items asynchronously
- Distributing work across multiple runs
- Maintaining state between action invocations

## Actions

### `producer`
Creates work items from input data. Customize this to fetch data from your source (API, database, file, etc.).

### `consumer`
Processes work items one at a time. Customize this with your business logic.

### `queue_status`
Returns statistics about the work items queue.

## Usage

Run `action-server start --address 127.0.0.1` from the generated project. In the Runtime UI or a client connected to its authenticated `/mcp` endpoint:

1. Call `producer` with `{"items":"[{\"name\":\"item1\"},{\"name\":\"item2\"}]"}`.
2. Call `consumer` with `{"max_items":1}`. Verify the first payload, then repeat to retrieve the second.
3. Call `queue_status` with `{"queue_name":"default"}` to inspect the queue statistics.

## Customization

- Modify `producer` to fetch data from your actual source
- Modify `consumer` to implement your processing logic
- Add error handling with `BusinessException` for expected failures
- Use `outputs.create()` to pass results between workflow steps
