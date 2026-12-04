Read when a Next.js project has a `nextjs-agent-rules` block.

# Next.js: generated agent rules

`next dev` may write a managed `<!-- BEGIN:nextjs-agent-rules --> ... <!-- END:nextjs-agent-rules -->` block. Never edit inside the markers; put project rules outside. Commit legitimate generated changes with the related work. After an upgrade, run dev and check whether the block was refreshed. The generator is in the installed package (typically `next/dist/server/lib/generate-agent-files.js`).
