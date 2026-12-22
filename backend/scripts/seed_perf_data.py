"""
Enterprise Synthetic Performance Data Seeder
---------------------------------------------
Populates realistic volume for load testing and performance characterization:
- Societies, Buildings, Floors, and Units
- Users, Auth Credentials, Society Memberships, and Resident assignments
- Notices with mixed priorities and target audiences
- Visitor Passes and Visitor Entry Logs

Usage:
    cd backend
    python -m scripts.seed_perf_data [--societies 10] [--users 1000] [--notices 2000] [--visitors 5000]
"""

import sys
import os
import uuid
import random
import time
import argparse
import asyncio
from datetime import datetime, timezone, timedelta

# Ensure backend root is on Python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import AsyncSessionLocal, engine
from app.authentication.security import PasswordHasher

from app.societies.models import (
    SocietyModel,
    BuildingModel,
    FloorModel,
    UnitModel,
    UnitResidentModel,
    UserSocietyRoleModel,
    SocietyStatus,
    UnitType,
    UnitStatus,
    ResidencyType,
    ResidentStatus,
    SocietyRole,
    MembershipStatus,
)
from app.authentication.models import (
    UserModel,
    AuthCredentialModel,
    UserRole,
    UserAccountStatus,
)
from app.notices.models import (
    NoticeModel,
    NoticeCategory,
    NoticePriority,
    NoticeTargetAudience,
)
from app.visitors.models import (
    VisitorPassModel,
    VisitorLogModel,
    VisitorType,
    VisitorPassStatus,
    VisitorLogStatus,
    EntryType,
)

# Benchmark test credential constants
DEFAULT_PASSWORD = "Password@123"
FIRST_NAMES = ["Aarav", "Aditi", "Rohan", "Priya", "Vikram", "Sneha", "Kunal", "Ananya", "Rahul", "Pooja", "Amit", "Neha"]
LAST_NAMES = ["Sharma", "Patel", "Verma", "Gupta", "Mehta", "Deshmukh", "Iyer", "Nair", "Reddy", "Singh", "Joshi", "Chopra"]
CITIES = ["Mumbai", "Bengaluru", "Pune", "Hyderabad", "Delhi NCR", "Chennai"]
NOTICE_TITLES = [
    "Annual General Meeting (AGM) Scheduled",
    "Scheduled Water Supply Maintenance",
    "Diwali Festival Celebration & Decoration",
    "Elevator Maintenance Notice for Block B",
    "Updated Visitor Parking Regulations",
    "Clubhouse Deep Cleaning Notice",
    "Fire Safety Drill and Evacuation Plan",
    "Swimming Pool Timings Revised",
    "Security Intercom System Upgrade",
    "Quarterly Maintenance Invoice Release",
]


async def seed_data(
    num_societies: int = 10,
    num_users: int = 1000,
    num_notices: int = 2000,
    num_visitors: int = 5000,
):
    print("=" * 70)
    print("⚡ STARTING ENTERPRISE SYNTHETIC DATA GENERATION")
    print(f"Target Scope: {num_societies} Societies | {num_users} Users | {num_notices} Notices | {num_visitors} Visitors")
    print("=" * 70)

    start_time = time.time()

    # Pre-compute bcrypt password hash once to save minutes of computation
    print("\n[1/5] Pre-computing Bcrypt password hash for test users...")
    hash_start = time.time()
    precomputed_password_hash = PasswordHasher.hash_password(DEFAULT_PASSWORD)
    print(f"      ✔ Done in {time.time() - hash_start:.2f}s (Reusing across all users)")

    async with AsyncSessionLocal() as session:
        # -------------------------------------------------------------
        # Step 1: Societies, Buildings, Floors, and Units
        # -------------------------------------------------------------
        print("\n[2/5] Generating Societies, Buildings, Floors, and Units...")
        societies = []
        buildings = []
        floors = []
        units = []

        total_units_needed = max(num_users, 1000)
        units_per_society = total_units_needed // num_societies
        buildings_per_society = 5
        floors_per_building = 5
        units_per_floor = max(1, units_per_society // (buildings_per_society * floors_per_building))

        for s_idx in range(num_societies):
            soc_id = uuid.uuid4()
            soc_name = f"Grand Palms Horizon {s_idx + 1}"
            society = SocietyModel(
                id=soc_id,
                name=soc_name,
                registration_no=f"REG-SOC-{int(time.time()) % 100000}-{s_idx + 1}",
                address=f"{100 + s_idx}, Palm Avenue, Sector {s_idx + 12}",
                city=random.choice(CITIES),
                state="Maharashtra",
                country="India",
                zipcode=f"4000{s_idx:02d}",
                email=f"admin@society{s_idx + 1}.com",
                phone=f"+9198765{s_idx:05d}",
                status=SocietyStatus.ACTIVE.value,
            )
            societies.append(society)

            for b_idx in range(buildings_per_society):
                bld_id = uuid.uuid4()
                bld_name = f"Wing {chr(65 + b_idx)}"
                building = BuildingModel(
                    id=bld_id,
                    society_id=soc_id,
                    name=bld_name,
                )
                buildings.append(building)

                for f_idx in range(1, floors_per_building + 1):
                    flr_id = uuid.uuid4()
                    floor = FloorModel(
                        id=flr_id,
                        building_id=bld_id,
                        floor_number=f_idx,
                        floor_name=f"Floor {f_idx}",
                    )
                    floors.append(floor)

                    for u_idx in range(1, units_per_floor + 1):
                        unit_num = f"{f_idx * 100 + u_idx}"
                        unit = UnitModel(
                            id=uuid.uuid4(),
                            floor_id=flr_id,
                            unit_number=unit_num,
                            unit_type=UnitType.FLAT.value,
                            status=UnitStatus.OCCUPIED.value,
                        )
                        units.append(unit)

        session.add_all(societies)
        session.add_all(buildings)
        session.add_all(floors)
        session.add_all(units)
        await session.commit()
        print(f"      ✔ Inserted {len(societies)} societies, {len(buildings)} buildings, {len(floors)} floors, {len(units)} units")

        # -------------------------------------------------------------
        # Step 2: Users, Credentials, Memberships & Resident Links
        # -------------------------------------------------------------
        print(f"\n[3/5] Generating {num_users} Users, Auth Credentials, and Unit Memberships...")
        users = []
        credentials = []
        roles = []
        residents = []

        now_utc = datetime.now(timezone.utc)

        for u_idx in range(num_users):
            user_id = uuid.uuid4()
            first_name = random.choice(FIRST_NAMES)
            last_name = random.choice(LAST_NAMES)
            email = f"perf_user_{u_idx + 1}@society.com"

            # Assign society and unit
            assigned_unit = units[u_idx % len(units)]
            # Find matching society for this unit
            assigned_society = societies[u_idx % len(societies)]

            is_admin = (u_idx == 0) or (u_idx % 100 == 0)
            role_val = SocietyRole.SOCIETY_ADMIN.value if is_admin else SocietyRole.RESIDENT.value
            user_role_val = UserRole.SOCIETY_ADMIN.value if is_admin else UserRole.RESIDENT.value

            user = UserModel(
                user_id=user_id,
                first_name=first_name,
                last_name=last_name,
                role=user_role_val,
                status=UserAccountStatus.ACTIVE.value,
                email_verified=True,
            )
            users.append(user)

            cred = AuthCredentialModel(
                user_id=user_id,
                provider="email",
                identifier=email,
                password_hash=precomputed_password_hash,
            )
            credentials.append(cred)

            role_record = UserSocietyRoleModel(
                id=uuid.uuid4(),
                user_id=user_id,
                society_id=assigned_society.id,
                unit_id=assigned_unit.id,
                role=role_val,
                status=MembershipStatus.ACTIVE.value,
            )
            roles.append(role_record)

            resident_record = UnitResidentModel(
                id=uuid.uuid4(),
                unit_id=assigned_unit.id,
                user_id=user_id,
                residency_type=ResidencyType.OWNER_RESIDING.value,
                is_primary_contact=True,
                status=ResidentStatus.ACTIVE.value,
            )
            residents.append(resident_record)

        # Batch insert users and credentials
        batch_size = 500
        for i in range(0, len(users), batch_size):
            session.add_all(users[i : i + batch_size])
            session.add_all(credentials[i : i + batch_size])
            session.add_all(roles[i : i + batch_size])
            session.add_all(residents[i : i + batch_size])
            await session.commit()

        print(f"      ✔ Inserted {len(users)} users, auth credentials, roles, and unit residents")

        # -------------------------------------------------------------
        # Step 3: Notices (Distributed across societies)
        # -------------------------------------------------------------
        print(f"\n[4/5] Generating {num_notices} Notices...")
        notices = []
        categories = [c.value for c in NoticeCategory]
        priorities = [p.value for p in NoticePriority]

        for n_idx in range(num_notices):
            soc = societies[n_idx % len(societies)]
            admin_user = users[0]  # Author is primary admin

            notice = NoticeModel(
                id=uuid.uuid4(),
                society_id=soc.id,
                created_by_user_id=admin_user.user_id,
                title=f"{random.choice(NOTICE_TITLES)} - Ref #{n_idx + 101}",
                content=(
                    f"Dear Residents of {soc.name},\n\n"
                    f"Please be advised regarding upcoming community activities. "
                    f"Kindly adhere to management guidelines. For queries, contact committee office.\n\n"
                    f"Notice Sequence: #{n_idx + 1}"
                ),
                category=random.choice(categories),
                priority=random.choice(priorities),
                target_audience=NoticeTargetAudience.ALL.value,
                is_pinned=(n_idx % 25 == 0),
                published_at=now_utc - timedelta(days=random.randint(0, 60)),
            )
            notices.append(notice)

        for i in range(0, len(notices), batch_size):
            session.add_all(notices[i : i + batch_size])
            await session.commit()

        print(f"      ✔ Inserted {len(notices)} notices across {len(societies)} societies")

        # -------------------------------------------------------------
        # Step 4: Visitor Passes & Visitor Entry Logs
        # -------------------------------------------------------------
        print(f"\n[5/5] Generating {num_visitors} Visitor Passes and Logs...")
        passes = []
        logs = []
        visitor_types = [t.value for t in VisitorType]

        for v_idx in range(num_visitors):
            soc = societies[v_idx % len(societies)]
            unit = units[v_idx % len(units)]
            resident_user = users[v_idx % len(users)]

            pass_id = uuid.uuid4()
            v_name = f"{random.choice(FIRST_NAMES)} {random.choice(LAST_NAMES)}"
            v_phone = f"+9198{random.randint(10000000, 99999999)}"
            passcode = f"{random.randint(100000, 999999)}"
            token_qr = f"{uuid.uuid4().hex}{uuid.uuid4().hex}"

            created_days_ago = random.randint(0, 30)
            valid_start = now_utc - timedelta(days=created_days_ago, hours=random.randint(1, 4))
            valid_end = valid_start + timedelta(hours=8)

            v_pass = VisitorPassModel(
                id=pass_id,
                society_id=soc.id,
                unit_id=unit.id,
                created_by_user_id=resident_user.user_id,
                visitor_name=v_name,
                visitor_phone=v_phone,
                visitor_type=random.choice(visitor_types),
                passcode=passcode,
                qr_code_token=token_qr,
                valid_from=valid_start,
                valid_until=valid_end,
                status=VisitorPassStatus.ACTIVE.value,
                vehicle_number=f"MH-{random.randint(10, 48)}-AB-{random.randint(1000, 9999)}",
            )
            passes.append(v_pass)

            # Generate corresponding entry log
            log = VisitorLogModel(
                id=uuid.uuid4(),
                society_id=soc.id,
                unit_id=unit.id,
                pass_id=pass_id,
                visitor_name=v_name,
                visitor_phone=v_phone,
                visitor_type=v_pass.visitor_type,
                entry_type=EntryType.PRE_APPROVED.value,
                status=VisitorLogStatus.CHECKED_OUT.value if v_idx % 2 == 0 else VisitorLogStatus.INSIDE.value,
                vehicle_number=v_pass.vehicle_number,
                gate_number=f"Gate {random.randint(1, 3)}",
                check_in_time=valid_start + timedelta(minutes=random.randint(5, 30)),
                check_out_time=valid_start + timedelta(hours=random.randint(1, 3)) if v_idx % 2 == 0 else None,
            )
            logs.append(log)

        for i in range(0, len(passes), batch_size):
            session.add_all(passes[i : i + batch_size])
            session.add_all(logs[i : i + batch_size])
            await session.commit()

        print(f"      ✔ Inserted {len(passes)} visitor passes and {len(logs)} entry logs")

    total_duration = time.time() - start_time
    print("\n" + "=" * 70)
    print(f"🎉 DATA SEEDING COMPLETE in {total_duration:.2f} seconds!")
    print(f"Primary Test User: perf_user_1@society.com")
    print(f"Test Password:     {DEFAULT_PASSWORD}")
    print(f"Target Society ID: {societies[0].id}")
    print("=" * 70)


def main():
    parser = argparse.ArgumentParser(description="Seed synthetic performance test data.")
    parser.add_argument("--societies", type=int, default=10, help="Number of societies")
    parser.add_argument("--users", type=int, default=1000, help="Number of residents/users")
    parser.add_argument("--notices", type=int, default=2000, help="Number of notices")
    parser.add_argument("--visitors", type=int, default=5000, help="Number of visitor passes & logs")

    args = parser.parse_args()

    asyncio.run(
        seed_data(
            num_societies=args.societies,
            num_users=args.users,
            num_notices=args.notices,
            num_visitors=args.visitors,
        )
    )


if __name__ == "__main__":
    main()
