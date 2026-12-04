Read when sqlalchemy or alembic appears in pyproject.toml or requirements.

# SQLAlchemy 2.0 (FastAPI)

Detect: `pip show sqlalchemy alembic pydantic`. Use 2.0-style only (`Mapped`/`mapped_column`, `select()`, `session.scalars`); no legacy `Query`, `declarative_base()`-style mixing, or `orm_mode`. Docs: `https://docs.sqlalchemy.org/en/20/`, `https://alembic.sqlalchemy.org`.

## Migrations (data-loss safeguards)

- `alembic upgrade head --sql` is the dry run.
- `--autogenerate` misses: column/table renames (emitted as drop + add, data loss), `CHECK` constraints, new enum values, some server defaults. Always review the revision; `op.execute` (SQL/data migrations) needs user approval (see SKILL.md). Set `compare_type=True`.
- Import every model module in `env.py` so `Base.metadata` is complete.

## Rules and pitfalls

- Annotation is the schema: `Mapped[X]` = NOT NULL, `Mapped[X | None]` = nullable. Use `Numeric` + `Decimal` for money. Declare FK `ondelete` and indexes explicitly.
- `lazy="raise"` on every relationship so implicit lazy loads (N+1, or after session close, fatal in async: `MissingGreenlet`) fail loudly; always set a loader per query:
  - many-to-one / one-to-one: `joinedload`
  - one-to-many / many-to-many: `selectinload` (`joinedload` on collections multiplies rows and requires `.unique()`)
  - filter on the relation: `.join()` + `contains_eager()`
- Async: `create_async_engine` with an async driver URL (`postgresql+asyncpg://`), `pool_pre_ping=True`; `async_sessionmaker(expire_on_commit=False, autoflush=False)` (otherwise post-commit attribute access triggers refresh and errors). One session per request via `Depends`; never a global session; never share a session across tasks.
- Repositories do not commit; the Application layer / Unit of Work owns the transaction (`async with uow:` commit on success, rollback on exception, or `async with session.begin()`).
- Repositories return domain entities (map via `to_domain`), never ORM models. Endpoints never return ORM models (lazy load outside session, leaked columns, contract coupled to schema). Pydantic v2: `ConfigDict(from_attributes=True)`, `model_validate`.
- Raw SQL (`text()`, `session.execute("...")`) needs user approval (see SKILL.md). If approved, bound parameters only, never f-strings.
- Always cap `limit` on list queries; provide a deterministic `order_by` when using offset.
