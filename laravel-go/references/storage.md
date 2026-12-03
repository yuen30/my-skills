# File storage

The `storage` package gives one API for files on local disk, Laravel Cloud Object Storage, and S3-compatible storage. Every function takes a ctx first (`r` in handlers, the received `ctx` in commands and jobs).

## Disks

`FILESYSTEM_DISK` names the default disk, which the package-level functions use.

| Disk | Location | Access |
| --- | --- | --- |
| `local` | `storage/app/private` (default) | Your handlers and temporary URLs |
| `public` | `storage/app/public` | Anyone, from `/storage` |
| `s3` | Bucket from `AWS_*`, once `AWS_BUCKET` is set | Whoever the bucket policy allows |

Add disks in the `configure` func of the app's options ([configuration.md](configuration.md)). A local root is relative to the base path:

```go
func configure(cfg *config.Config, env *config.Env) {
	cfg.Filesystems.Disks["documents"] = config.LocalDisk{Root: "storage/app/documents"}
}
```

### Mount and Public

- `public` serves at `/storage`, so `avatars/1.png` is served at `/storage/avatars/1.png`.
- An added local disk isn't served until you give it a `Mount` (a URL path).
- With only `Mount`, files download only through temporary URLs. Add `Public: true` for direct downloads.
- An app route on the same path as a mount wins.

### Laravel Cloud Object Storage

- Each deploy starts with a fresh disk and instances don't share one. Keep uploads in buckets. No AWS SDK is needed.
- An attached bucket adds a disk under the chosen name. It replaces a built-in disk with the same name (`local`, `public`). So code uses local disks in dev and buckets in prod unchanged.
- A bucket marked as the default disk in the dashboard becomes the default.
- Visibility is per bucket. Public bucket: public URLs on its domain. Private bucket: temporary URLs only, up to 7 days.
- Public and private files: attach a private bucket as default and a public bucket named `public`.
- From outside Cloud (local dev), add `config.CloudDisk{Bucket, Endpoint, URL, Credentials: config.AWSCredentials{...}}`. Leave out `URL` for a private bucket.

### S3-compatible disks

- Set `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_DEFAULT_REGION`, `AWS_BUCKET`. Setting `AWS_BUCKET` adds `s3`. Laravel signs requests itself, with no SDK.
- Works with R2, Spaces, MinIO: `AWS_ENDPOINT`. Set `AWS_USE_PATH_STYLE_ENDPOINT=true` for MinIO. Set `AWS_DEFAULT_REGION=auto` for R2.
- `AWS_URL` sets the start of public URLs (e.g. a CDN). The bucket policy decides readability. Laravel never changes file permissions.
- Another bucket: `config.S3Disk{Bucket, Region, Endpoint, PathStyle, URL, Credentials}`.

Credential chain when a disk has no keys:

1. `AWS_*` env vars.
2. The profile from `AWS_PROFILE` (works with `aws sso login`).
3. The EC2/ECS/EKS role. Temporary credentials refresh before they expire.

The region comes from the same chain, defaulting to `us-east-1`. On AWS, prefer an IAM role over keys in `.env`.

### Read-through disks

For migrating between disks with no downtime:

```go
cfg.Filesystems.Disks["uploads"] = config.ReadThroughDisk{Primary: "s3", Fallback: "local"}
```

- Reads try the primary first, then the fallback. Writes always go to the primary.
- A fallback hit is copied to the primary. If the copy fails, it is logged and the read still succeeds. Set `Promotion: config.PromoteRequired` to make the copy required, or `config.PromoteNever` to skip it.
- Delete removes from both disks.

## Getting a disk

- `storage.Use("s3")` returns a disk with the same methods. It panics on an unknown name.
- Some funcs take a disk value (e.g. `web.DiskDownload`). `storage.From(ctx)` is the default disk. `storage.From(r).Disk("public")` returns another.
- On-demand disk: `storage.From(ctx).Build(config.LocalDisk{Root: "/var/imports"})`. A built local disk has no mount and no URLs, but can still send downloads. A built S3 or Cloud disk generates URLs as usual.
- Paths are relative to the disk root. A path starting with `/` or containing a `..` segment fails with `fs.ErrInvalid`.

## Reading

- `storage.Get(ctx, path)` returns bytes. `storage.JSON[T](ctx, path)` decodes.
- Both refuse files over 8 MiB with `storage.ErrTooLarge`. Use `GetWithLimit(ctx, path, n)`, or `ReadStream`.
- `ReadStream` returns a `*storage.File` (an `io.ReadSeekCloser`). Always `defer file.Close()`.
- `storage.Exists` / `storage.Missing`.
- A missing file gives `fs.ErrNotExist`. `web.Fail` maps it to 500, which suits a bug. When the request names the file, check `errors.Is(err, fs.ErrNotExist)` and return `web.Abort(http.StatusNotFound)`.

### Downloads

- `web.DiskDownload(storage.From(r), path, "Invoice.pdf")` prompts a save. Pass `""` to use the path's filename.
- `web.DiskFile` displays the file inline. Both return 404 for a missing file.
- Downloads go through your handler, so authorize each request there. Use this for private files rather than public URLs.

### URLs

- `URL(ctx, path)` gives a public URL on `public`, a local disk with `Public`, a public Cloud bucket, or S3 (`AWS_URL` or the bucket's own URL).
- `storage.TemporaryURL(r, path, 5*time.Minute)`. A local disk signs with the app key and serves from its mount. S3 and Cloud send the browser to the bucket.
- `storage.TemporaryUploadURL(r, path, ttl)` returns `URL`, `Method` and `Header` for direct browser uploads. This keeps big files off the app on S3/Cloud.

### Metadata

- `Size`, `LastModified`, `MimeType`, or a disk's `Metadata` (`Size`, `ContentType`, `LastModified`).
- SECURITY: `MimeType` comes from the file name or the storage service, not from the bytes. Never use it for security checks.

## Writing

- `storage.Put(ctx, path, bytes)` replaces any existing file and holds it all in memory.
- `WriteStream(ctx, path, reader)` streams large files. It pairs with `ReadStream` and with the HTTP client's `Stream` ([http-client.md](http-client.md)).
- `Copy` / `Move` stay within one disk. `CopyToDisk` / `MoveToDisk(ctx, path, dest, destPath)` move across disks; pass `""` to keep the path. A cross-disk move deletes the original only after a successful copy.

### Uploads

Uploads arrive as `*web.Upload` fields on a validated struct ([validation.md](validation.md), [requests.md](requests.md)).

- `form.Avatar.Store(r, storage.Use("public"), "avatars")` saves under a random name with an extension that matches the contents. It returns the path to store in the DB. Pass `storage.From(r)` for the default disk.
- `StoreAs(r, disk, dir, name)` lets you choose the name. `Extension()` inspects the bytes, so after `rule.Image` it is always an image extension.
- SECURITY: never pass the upload's `Name` to `StoreAs`. Users control it and could overwrite another user's file. Build the name from trusted data, e.g. the user ID plus `Extension()`.

## Deleting and directories

- `storage.Delete` succeeds when the path doesn't exist.
- `Files`, `AllFiles` (recursive), `Directories` and `AllDirectories` return iterators: `for path, err := range storage.Files(r, "reports")`.
- `MakeDirectory` creates parents. `DirectoryExists`. `DeleteDirectory` removes all contents.

## Testing

- `tests.New(t, laraveltest.FakeDisk("public"))` replaces each named disk, including `s3`, with an empty temp dir. With no names it fakes the default disk.
- `client.Disk("public").AssertExists(path)`, `AssertMissing`, `AssertContents`.
- Faked disks keep their mount, so URLs work. A faked S3 disk serves at `/<name>`.
- Each test gets its own directory, so parallel tests never share files.
