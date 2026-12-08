import csv
import re
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query, Response, status
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator


ENROLLMENTS_CSV_PATH = Path(__file__).with_name("enrollments.csv")
CSV_FIELDNAMES = [
    "enrollment_id",
    "student_name",
    "email",
    "course",
    "fee_paid",
    "status",
]
COURSE_FEES = {
    "Python": 12000,
    "Playwright": 15000,
    "FastAPI": 10000,
}
CourseName = Literal["Python", "Playwright", "FastAPI"]
EnrollmentStatus = Literal["Active", "Completed", "Cancelled"]
EMAIL_PATTERN = re.compile(
    r"^[A-Z0-9.!#$%&'*+/=?^_`{|}~-]+@"
    r"(?:[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?\.)+"
    r"[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?$",
    re.IGNORECASE,
)
_last_issued_id = 0

@asynccontextmanager
async def lifespan(_: FastAPI):
    print("Course enrollment API: http://localhost:8000/enrollments", flush=True)
    print("Swagger docs: http://localhost:8000/docs", flush=True)
    yield


app = FastAPI(
    title="Course Enrollment Management API",
    description="Manage course enrollments using a CSV file as persistent storage.",
    version="1.0.0",
    lifespan=lifespan,
)


class EmailModel(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    @field_validator("email", check_fields=False)
    @classmethod
    def validate_email_format(cls, value: str) -> str:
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


class EnrollmentCreate(EmailModel):
    student_name: str = Field(min_length=1)
    email: str
    course: CourseName
    fee_paid: int = Field(ge=0)


class EnrollmentReplace(EmailModel):
    student_name: str = Field(min_length=1)
    email: str
    course: CourseName
    fee_paid: int = Field(ge=0)
    status: EnrollmentStatus


class EnrollmentPatch(EmailModel):
    student_name: str | None = Field(default=None, min_length=1)
    email: str | None = None
    course: CourseName | None = None
    fee_paid: int | None = Field(default=None, ge=0)
    status: EnrollmentStatus | None = None


class EnrollmentFields(EmailModel):
    student_name: str = Field(min_length=1)
    email: str
    course: CourseName
    fee_paid: int = Field(ge=0)
    status: EnrollmentStatus


def ensure_csv_file() -> None:
    if not ENROLLMENTS_CSV_PATH.exists() or ENROLLMENTS_CSV_PATH.stat().st_size == 0:
        write_enrollments([])


def read_enrollments() -> list[dict[str, str]]:
    ensure_csv_file()
    with ENROLLMENTS_CSV_PATH.open(
        mode="r",
        newline="",
        encoding="utf-8",
    ) as csvfile:
        return list(csv.DictReader(csvfile))


def write_enrollments(enrollments: list[dict[str, object]]) -> None:
    with ENROLLMENTS_CSV_PATH.open(
        mode="w",
        newline="",
        encoding="utf-8",
    ) as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=CSV_FIELDNAMES)
        writer.writeheader()
        writer.writerows(
            {field: enrollment.get(field, "") for field in CSV_FIELDNAMES}
            for enrollment in enrollments
        )


def next_enrollment_id(enrollments: list[dict[str, str]]) -> str:
    global _last_issued_id

    existing_ids = {enrollment["enrollment_id"] for enrollment in enrollments}
    largest_existing_id = max(
        (int(enrollment_id) for enrollment_id in existing_ids if enrollment_id.isdigit()),
        default=0,
    )
    candidate = max(time.time_ns(), largest_existing_id + 1, _last_issued_id + 1)
    while str(candidate) in existing_ids:
        candidate += 1
    _last_issued_id = candidate
    return str(candidate)


def validate_fee_and_status(enrollment: EnrollmentFields) -> None:
    course_fee = COURSE_FEES[enrollment.course]
    if enrollment.fee_paid > course_fee:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"fee_paid cannot exceed the {enrollment.course} course fee of {course_fee}.",
        )
    if enrollment.status == "Completed" and enrollment.fee_paid != course_fee:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="An enrollment can be Completed only after the full course fee is paid.",
        )


def ensure_email_is_unique(
    enrollments: list[dict[str, str]],
    email: str,
    excluding_id: str | None = None,
) -> None:
    normalized_email = email.casefold()
    duplicate = any(
        enrollment["email"].casefold() == normalized_email
        and enrollment["enrollment_id"] != excluding_id
        for enrollment in enrollments
    )
    if duplicate:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An enrollment with this email already exists.",
        )


def update_existing_enrollment(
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
            detail=f"Enrollment {enrollment_id} was not found.",
        )

    values = {
        "student_name": existing["student_name"],
        "email": existing["email"],
        "course": existing["course"],
        "fee_paid": int(existing["fee_paid"]),
        "status": existing["status"],
    }
    values.update(changes)
    try:
        validated = EnrollmentFields.model_validate(values)
    except ValidationError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=error.errors(),
        ) from error

    validate_fee_and_status(validated)
    if existing["status"] == "Cancelled" and validated.status != "Cancelled":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A Cancelled enrollment cannot be changed to another status.",
        )
    ensure_email_is_unique(enrollments, validated.email, str(enrollment_id))

    updated = {
        "enrollment_id": str(enrollment_id),
        **validated.model_dump(),
    }
    enrollments[enrollments.index(existing)] = updated
    write_enrollments(enrollments)
    return {field: str(updated[field]) for field in CSV_FIELDNAMES}


@app.get("/enrollments")
def get_enrollments(
    course: CourseName | None = Query(default=None),
    status_filter: EnrollmentStatus | None = Query(default=None, alias="status"),
    search: str | None = Query(default=None),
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
            detail=f"Enrollment {enrollment_id} was not found.",
        )
    return enrollment


@app.post("/enrollments", status_code=status.HTTP_201_CREATED)
def create_enrollment(enrollment: EnrollmentCreate) -> dict[str, str]:
    enrollments = read_enrollments()
    ensure_email_is_unique(enrollments, enrollment.email)
    values = EnrollmentFields(
        **enrollment.model_dump(),
        status="Active",
    )
    validate_fee_and_status(values)

    created = {
        "enrollment_id": next_enrollment_id(enrollments),
        **values.model_dump(),
    }
    enrollments.append(created)
    write_enrollments(enrollments)
    return {field: str(created[field]) for field in CSV_FIELDNAMES}


@app.put("/enrollments/{enrollment_id}")
def replace_enrollment(
    enrollment_id: int,
    enrollment: EnrollmentReplace,
) -> dict[str, str]:
    return update_existing_enrollment(enrollment_id, enrollment.model_dump())


@app.patch("/enrollments/{enrollment_id}")
def patch_enrollment(
    enrollment_id: int,
    enrollment: EnrollmentPatch,
) -> dict[str, str]:
    changes = enrollment.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Provide at least one field to update.",
        )
    return update_existing_enrollment(enrollment_id, changes)


@app.delete(
    "/enrollments/{enrollment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
)
def delete_enrollment(enrollment_id: int) -> Response:
    enrollments = read_enrollments()
    remaining = [
        enrollment
        for enrollment in enrollments
        if enrollment["enrollment_id"] != str(enrollment_id)
    ]
    if len(remaining) == len(enrollments):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Enrollment {enrollment_id} was not found.",
        )

    write_enrollments(remaining)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


ensure_csv_file()
