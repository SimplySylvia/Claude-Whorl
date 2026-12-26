### Added

- **A flow leads on to the worker.** Below a step that puts a job in a queue, starts a task or sends an event is a box for the code that picks it up. Open it to follow the work. This works for Bull, BullMQ, NestJS, Trigger.dev and Inngest, when the code names the queue.
- **Each queue has its own box on the first picture,** up to six of them. It opens its workers.

### Changed

- **Queues, jobs and events go by their real names,** also when a constant from another file holds the name.
