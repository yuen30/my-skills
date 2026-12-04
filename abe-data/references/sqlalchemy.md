Read when sqlalchemy or alembic appears in pyproject.toml or requirements.

# SQLAlchemy 2.0 (FastAPI)

Detect: `pip show sqlalchemy alembic pydantic`. Use 2.0-style only (`Mapped`/`mapped_column`, `select()`, `session.scalars`); no legacy `Query`, `declarative_base()`-style mixing, or `orm_mode`. Docs: `https://docs.sqlalchemy.org/en/20/`, `https://alembic.sqlalchemy.org`.

## Layout (project convention)

`app/domain` (entities/ports, no SQLAlchemy), `app/application/use_cases`, `app/infrastructure/db/{base.py,session.py,models/,repositories/}`, `app/api/{routers,schemas}` (Pydantic DTOs), `alembic/{env.py,versions/}`.

## Migrations (data-loss safeguards)

- `alembic init -t async alembic`; `alembic revision --autogenerate -m "..."`; `alembic upgrade head --sql` is the dry run; `alembic current`/`history` to inspect.
- `--autogenerate` misses: column/table renames (emitted as drop + add, data loss), `CHECK` constraints, new enum values, some server defaults. Always review and hand-edit the revision. Set `compare_type=True`.
- Additive-first, separate revisions: (1) add nullable column, (2) backfill (`op.execute`), (3) `alter_column(nullable=False)` / drop old. Write `downgrade()` for every revision. Destructive changes need explicit approval. Never edit applied revisions.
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
- Raw SQL only via `text()` with bound parameters, never f-strings.
- Always cap `limit` on list queries; provide a deterministic `order_by` when using offset.
