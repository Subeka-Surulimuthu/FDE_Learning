import csv
import os
import re
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

@asynccontextmanager
async def lifespan(_: FastAPI):
    print("Enrollment API: http://localhost:8000/enrollments", flush=True)
    print("Swagger docs: http://localhost:8000/docs", flush=True)
    yield


app = FastAPI(lifespan=lifespan)
ENROLLMENTS_CSV_PATH = Path(__file__).with_name("enrollments.csv")
CSV_FIELDNAMES = [
    "enrollment_id",
    "student_name",
    "email",
    "course",
    "fee_paid",
    "status",
]
CourseName = Literal["Python", "Playwright", "FastAPI"]
EnrollmentStatus = Literal["Active", "Completed", "Cancelled"]
COURSE_FEES = {
    "Python": 12000,
    "Playwright": 15000,
    "FastAPI": 10000,
}
EMAIL_PATTERN = re.compile(
    r"^[A-Z0-9.!#$%&'*+/=?^_`{|}~-]+@"
    r"(?:[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?\.)+"
    r"[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?$",
    re.IGNORECASE,
)
class EnrollmentInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    @field_validator("email", check_fields=False)
    @classmethod
    def validate_email(cls, value: str | None) -> str:
        if value is None:
            raise ValueError("email cannot be null")
        local_part, separator, domain = value.partition("@")
        if (
            not separator
            or len(local_part) > 64
            or len(domain) > 253
            or local_part.startswith(".")
            or local_part.endswith(".")
            or ".." in local_part
            or not EMAIL_PATTERN.fullmatch(value)
        ):
            raise ValueError("email must have a valid email format")
        return value


class EnrollmentCreate(EnrollmentInput):
    student_name: str = Field(min_length=1)
    email: str
    course: CourseName
    fee_paid: int = Field(ge=0, strict=True)


class EnrollmentReplace(EnrollmentCreate):
    status: EnrollmentStatus


class EnrollmentPatch(EnrollmentInput):
    student_name: str | None = Field(default=None, min_length=1)
    email: str | None = None
    course: CourseName | None = None
    fee_paid: int | None = Field(default=None, ge=0, strict=True)
    status: EnrollmentStatus | None = None


def write_enrollments(enrollments: list[dict[str, str]]) -> None:
    ENROLLMENTS_CSV_PATH.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            newline="",
            encoding="utf-8",
            dir=ENROLLMENTS_CSV_PATH.parent,
            suffix=".tmp",
            delete=False,
        ) as csvfile:
            temporary_path = Path(csvfile.name)
            writer = csv.DictWriter(csvfile, fieldnames=CSV_FIELDNAMES)
            writer.writeheader()
            writer.writerows(enrollments)
        os.replace(temporary_path, ENROLLMENTS_CSV_PATH)
        temporary_path = None
    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()


def create_enrollment(enrollment: EnrollmentCreate) -> dict[str, str]:
    enrollments = read_enrollments()
    if any(
        row["email"].casefold() == enrollment.email.casefold()
        for row in enrollments
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An enrollment with this email already exists.",
        )

    course_fee = COURSE_FEES[enrollment.course]
    if enrollment.fee_paid > course_fee:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                f"fee_paid cannot exceed the {enrollment.course} course fee "
                f"of {course_fee}."
            ),
        )

    existing_ids = {row["enrollment_id"] for row in enrollments}
    largest_existing_id = max(
        (int(value) for value in existing_ids if value.isdigit()),
        default=100,
    )
    new_id = largest_existing_id + 1
    while f"{new_id:03d}" in existing_ids:
        new_id += 1

    created = {
        "enrollment_id": f"{new_id:03d}",
        "student_name": enrollment.student_name,
        "email": enrollment.email,
        "course": enrollment.course,
        "fee_paid": str(enrollment.fee_paid),
        "status": "Active",
    }
    enrollments.append(created)
    write_enrollments(enrollments)
    return created


def update_enrollment_fields(
    enrollment_id: int,
    changes: dict[str, object],
) -> dict[str, str]:
    enrollments = read_enrollments()
    existing = next(
        (row for row in enrollments if row["enrollment_id"] == str(enrollment_id)),
        None,
    )
    if existing is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Enrollment with ID {enrollment_id} was not found.",
        )

    values: dict[str, object] = {
        "student_name": existing["student_name"],
        "email": existing["email"],
        "course": existing["course"],
        "fee_paid": int(existing["fee_paid"]),
        "status": existing["status"],
    }
    values.update(changes)
    try:
        replacement = EnrollmentReplace.model_validate(values)
    except ValidationError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=error.errors(),
        ) from error

    course_fee = COURSE_FEES[replacement.course]
    if replacement.fee_paid > course_fee:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                f"fee_paid cannot exceed the {replacement.course} course fee "
                f"of {course_fee}."
            ),
        )
    if replacement.status == "Completed" and replacement.fee_paid != course_fee:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="An enrollment can be Completed only after the full course fee is paid.",
        )
    if existing["status"] == "Cancelled" and replacement.status != "Cancelled":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A Cancelled enrollment cannot be changed to another status.",
        )
    if any(
        row["enrollment_id"] != str(enrollment_id)
        and row["email"].casefold() == replacement.email.casefold()
        for row in enrollments
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An enrollment with this email already exists.",
        )

    updated = {"enrollment_id": str(enrollment_id)}
    updated.update(
        {
            "student_name": replacement.student_name,
            "email": replacement.email,
            "course": replacement.course,
            "fee_paid": str(replacement.fee_paid),
            "status": replacement.status,
        }
    )
    enrollments[enrollments.index(existing)] = updated
    write_enrollments(enrollments)
    return updated


def read_enrollments() -> list[dict[str, str]]:
    if not ENROLLMENTS_CSV_PATH.exists() or ENROLLMENTS_CSV_PATH.stat().st_size == 0:
        with ENROLLMENTS_CSV_PATH.open(
            mode="w",
            newline="",
            encoding="utf-8",
        ) as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=CSV_FIELDNAMES)
            writer.writeheader()

    with ENROLLMENTS_CSV_PATH.open(
        mode="r",
        newline="",
        encoding="utf-8",
    ) as csvfile:
        reader = csv.DictReader(csvfile)
        if reader.fieldnames != CSV_FIELDNAMES:
            raise RuntimeError(
                f"Enrollment CSV must have this header: {','.join(CSV_FIELDNAMES)}"
            )
        return list(reader)


@app.get("/enrollments")
def get_enrollments(
    course: Annotated[CourseName | None, Query()] = None,
    status_filter: Annotated[
        EnrollmentStatus | None,
        Query(alias="status"),
    ] = None,
    search: Annotated[str | None, Query()] = None,
) -> list[dict[str, str]]:
    enrollments = read_enrollments()
    normalized_search = (search or "").strip().casefold()

    return [
        enrollment
        for enrollment in enrollments
        if (course is None or enrollment["course"] == course)
        and (status_filter is None or enrollment["status"] == status_filter)
        and (
            not normalized_search
            or normalized_search in enrollment["student_name"].casefold()
        )
    ]


@app.get("/enrollments/{enrollment_id}")
def get_enrollment(enrollment_id: int) -> dict[str, str]:
    enrollment = next(
        (
            row
            for row in read_enrollments()
            if row["enrollment_id"] == str(enrollment_id)
        ),
        None,
    )
    if enrollment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Enrollment with ID {enrollment_id} was not found.",
        )
    return enrollment


@app.post("/enrollments", status_code=status.HTTP_201_CREATED)
def post_enrollment(enrollment: EnrollmentCreate) -> dict[str, str]:
    return create_enrollment(enrollment)


@app.put("/enrollments/{enrollment_id}")
def put_enrollment(
    enrollment_id: int,
    enrollment: EnrollmentReplace,
) -> dict[str, str]:
    return update_enrollment_fields(enrollment_id, enrollment.model_dump())


@app.patch("/enrollments/{enrollment_id}")
def patch_enrollment(
    enrollment_id: int,
    enrollment: EnrollmentPatch,
) -> dict[str, str]:
    changes = enrollment.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Provide at least one field to update.",
        )
    return update_enrollment_fields(enrollment_id, changes)


@app.delete(
    "/enrollments/{enrollment_id}",
    status_code=status.HTTP_200_OK,
)
def delete_enrollment(enrollment_id: int) -> dict[str, int | str]:
    enrollments = read_enrollments()
    remaining = [
        enrollment
        for enrollment in enrollments
        if enrollment["enrollment_id"] != str(enrollment_id)
    ]
    if len(remaining) == len(enrollments):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Enrollment with ID {enrollment_id} was not found.",
        )

    write_enrollments(remaining)
    return {
        "enrollment_id": enrollment_id,
        "message": f"Enrollment ID {enrollment_id} deleted successfully.",
    }