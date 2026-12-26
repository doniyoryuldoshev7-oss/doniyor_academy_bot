from datetime import datetime
from sqlalchemy import String, Boolean, Float, ForeignKey, DateTime, Integer, Text, BigInteger, LargeBinary, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .db import Base

class User(Base):
    __tablename__="users"
    id: Mapped[int]=mapped_column(primary_key=True)
    telegram_id: Mapped[int]=mapped_column(BigInteger, unique=True,index=True)
    username: Mapped[str|None]=mapped_column(String(255))
    full_name: Mapped[str]=mapped_column(String(255))
    created_at: Mapped[datetime]=mapped_column(DateTime,default=datetime.utcnow)
    total_tests: Mapped[int]=mapped_column(Integer,default=0)
    total_questions: Mapped[int]=mapped_column(Integer,default=0)
    correct_answers: Mapped[int]=mapped_column(Integer,default=0)
    total_score: Mapped[int]=mapped_column(Integer,default=0)
    is_blocked: Mapped[bool]=mapped_column(Boolean,default=False)
    phone_number: Mapped[str | None]=mapped_column(String(30))
    group_name: Mapped[str | None]=mapped_column(String(100))
    registration_status: Mapped[str]=mapped_column(String(20),default="pending")
    lang: Mapped[str | None]=mapped_column(String(5), nullable=True)

class Subject(Base):
    __tablename__="subjects"
    id: Mapped[int]=mapped_column(primary_key=True)
    name: Mapped[str]=mapped_column(String(255),unique=True)
    description: Mapped[str|None]=mapped_column(Text)
    is_active: Mapped[bool]=mapped_column(Boolean,default=True)
    topics: Mapped[list["Topic"]]=relationship(back_populates="subject",cascade="all, delete-orphan")

class Topic(Base):
    __tablename__="topics"
    id: Mapped[int]=mapped_column(primary_key=True)
    subject_id: Mapped[int]=mapped_column(ForeignKey("subjects.id",ondelete="CASCADE"))
    name: Mapped[str]=mapped_column(String(255))
    subject: Mapped["Subject"]=relationship(back_populates="topics")
    questions: Mapped[list["Question"]]=relationship(back_populates="topic",cascade="all, delete-orphan")

class Question(Base):
    __tablename__ = "questions"
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=__import__("sqlalchemy").true())
    # Saralash holati (app/services/saralash.py): ok | new | later | undo
    review: Mapped[str] = mapped_column(String(10), default="ok", server_default="ok")
    qk_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)  # qayta ko'rikda «✅ qoldirilgan» vaqti

    id: Mapped[int] = mapped_column(primary_key=True)

    topic_id: Mapped[int] = mapped_column(
        ForeignKey("topics.id", ondelete="CASCADE")
    )

    text: Mapped[str | None] = mapped_column(Text, nullable=True)

    image_path: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True
    )


    question_mode: Mapped[str] = mapped_column(
        String(20),
        default="closed"
    )

    option_a: Mapped[str | None] = mapped_column(Text, nullable=True)
    option_b: Mapped[str | None] = mapped_column(Text, nullable=True)
    option_c: Mapped[str | None] = mapped_column(Text, nullable=True)
    option_d: Mapped[str | None] = mapped_column(Text, nullable=True)

    correct_option: Mapped[str | None] = mapped_column(
        String(1),
        nullable=True
    )

    correct_answer: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    explanation: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    topic: Mapped["Topic"] = relationship(
        back_populates="questions"
    )


class QuestionTranslation(Base):
    """Savolning boshqa tildagi varianti (ru/en). Variantlar tartibi va to'g'ri javob harfi asl savolniki bilan bir xil."""
    __tablename__ = "question_translations"
    __table_args__ = (UniqueConstraint("question_id", "lang", name="uq_question_translation"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    question_id: Mapped[int] = mapped_column(ForeignKey("questions.id", ondelete="CASCADE"), index=True)
    lang: Mapped[str] = mapped_column(String(5))
    text: Mapped[str | None] = mapped_column(Text, nullable=True)
    option_a: Mapped[str | None] = mapped_column(Text, nullable=True)
    option_b: Mapped[str | None] = mapped_column(Text, nullable=True)
    option_c: Mapped[str | None] = mapped_column(Text, nullable=True)
    option_d: Mapped[str | None] = mapped_column(Text, nullable=True)
    explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    # ok — o'quvchilarga ko'rinadi; stale — o'zbekcha matn o'zgargan, eskirgan (yashirin);
    # ai — tekin AI taklifi, admin ✅ bosmaguncha yashirin
    holat: Mapped[str] = mapped_column(String(10), default="ok", server_default="ok")


class GroupQuiz(Base):
    __tablename__ = "group_quizzes"

    id: Mapped[int] = mapped_column(primary_key=True)
    chat_id: Mapped[int] = mapped_column(BigInteger, index=True)
    creator_telegram_id: Mapped[int] = mapped_column(BigInteger, index=True)
    topic_id: Mapped[int] = mapped_column(
        ForeignKey("topics.id", ondelete="CASCADE")
    )
    mode: Mapped[str] = mapped_column(
        String(20),
        default="question"
    )
    question_ids_json: Mapped[str] = mapped_column(Text)
    poll_map_json: Mapped[str] = mapped_column(
        Text,
        default="{}"
    )
    status: Mapped[str] = mapped_column(
        String(20),
        default="active"
    )
    total_questions: Mapped[int] = mapped_column(
        Integer,
        default=0
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow
    )


class GroupQuizParticipant(Base):
    __tablename__ = "group_quiz_participants"

    id: Mapped[int] = mapped_column(primary_key=True)
    group_quiz_id: Mapped[int] = mapped_column(
        ForeignKey("group_quizzes.id", ondelete="CASCADE"),
        index=True
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True
    )
    score: Mapped[int] = mapped_column(
        Integer,
        default=0
    )
    answered: Mapped[int] = mapped_column(
        Integer,
        default=0
    )
    joined_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow
    )
    attempt_id: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True
    )


class GroupQuizAnswer(Base):
    __tablename__ = "group_quiz_answers"

    id: Mapped[int] = mapped_column(primary_key=True)
    group_quiz_id: Mapped[int] = mapped_column(
        ForeignKey("group_quizzes.id", ondelete="CASCADE"),
        index=True
    )
    participant_id: Mapped[int] = mapped_column(
        ForeignKey("group_quiz_participants.id", ondelete="CASCADE"),
        index=True
    )
    question_id: Mapped[int] = mapped_column(Integer)
    selected_option: Mapped[str] = mapped_column(
        String(20)
    )
    is_correct: Mapped[bool] = mapped_column(
        Boolean,
        default=False
    )
    answered_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow
    )

class TestAttempt(Base):
    __tablename__="test_attempts"
    id: Mapped[int]=mapped_column(primary_key=True)
    user_id: Mapped[int]=mapped_column(ForeignKey("users.id",ondelete="CASCADE"))
    topic_id: Mapped[int]=mapped_column(ForeignKey("topics.id",ondelete="CASCADE"))
    total: Mapped[int]=mapped_column(Integer)
    correct: Mapped[int]=mapped_column(Integer)
    score: Mapped[int]=mapped_column(Integer)
    source: Mapped[str]=mapped_column(String(20),default="quiz")
    created_at: Mapped[datetime]=mapped_column(DateTime,default=datetime.utcnow)

class AnswerLog(Base):
    __tablename__="answer_logs"
    id: Mapped[int]=mapped_column(primary_key=True)
    attempt_id: Mapped[int]=mapped_column(ForeignKey("test_attempts.id",ondelete="CASCADE"))
    question_id: Mapped[int]=mapped_column(ForeignKey("questions.id",ondelete="CASCADE"))
    selected_option: Mapped[str]=mapped_column(String(1))
    is_correct: Mapped[bool]=mapped_column(Boolean)
    resolved: Mapped[bool]=mapped_column(Boolean,default=False)
    question: Mapped["Question"] = relationship()


# Smart Takrorlash uchun alohida jadval
from sqlalchemy import UniqueConstraint as _UniqueConstraint


class SmartReview(Base):
    __tablename__ = "smart_reviews"

    __table_args__ = (
        _UniqueConstraint(
            "user_id", "question_id",
            name="uq_smart_review_user_question"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True
    )

    question_id: Mapped[int] = mapped_column(
        ForeignKey("questions.id", ondelete="CASCADE"),
        index=True
    )

    stage: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(20), default="active", nullable=False
    )

    error_count: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False
    )

    correct_streak: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False
    )

    next_review_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )

    last_reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=datetime.utcnow,
        nullable=False
    )


class QuestionEditorGrant(Base):
    __tablename__ = "question_editor_grants"

    id: Mapped[int] = mapped_column(primary_key=True)

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        nullable=False,
    )

    granted_by: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )

    granted_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow,
        nullable=False,
    )


class AdminRoleEvent(Base):
    __tablename__ = "admin_role_events"

    id: Mapped[int] = mapped_column(primary_key=True)

    actor_telegram_id: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )

    target_telegram_id: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )

    action: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow,
        nullable=False,
    )


# Ustoz topshiriqlari
class Assignment(Base):
    __tablename__ = "assignments"

    id: Mapped[int] = mapped_column(primary_key=True)

    topic_id: Mapped[int] = mapped_column(
        ForeignKey("topics.id", ondelete="CASCADE"),
        index=True,
    )

    created_by: Mapped[int] = mapped_column(BigInteger, index=True)

    # Kimga: aniq o'quvchi -> user_id, guruh -> group_name,
    # ikkalasi ham bo'sh bo'lsa, hammaga.
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )

    group_name: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    required_questions: Mapped[int] = mapped_column(Integer, default=10)

    note: Mapped[str | None] = mapped_column(Text, nullable=True)

    deadline: Mapped[datetime] = mapped_column(DateTime, index=True)

    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow,
    )


# O'qituvchi (ustoz) tizimi
class Teacher(Base):
    __tablename__ = "teachers"

    id: Mapped[int] = mapped_column(primary_key=True)

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        index=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow,
    )


class TeacherGroup(Base):
    __tablename__ = "teacher_groups"
    __table_args__ = (
        _UniqueConstraint("teacher_id", "group_name", name="uq_teacher_group"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    teacher_id: Mapped[int] = mapped_column(
        ForeignKey("teachers.id", ondelete="CASCADE"),
        index=True,
    )

    group_name: Mapped[str] = mapped_column(String(100))


# Imtihon rejimi
class Exam(Base):
    __tablename__ = "exams"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    subject_name: Mapped[str] = mapped_column(String(255))
    mode: Mapped[str] = mapped_column(String(10), default="milliy")
    created_by: Mapped[int] = mapped_column(BigInteger, index=True)
    group_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    duration_min: Mapped[int] = mapped_column(Integer, default=60)
    closes_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    is_open: Mapped[bool] = mapped_column(Boolean, default=True)
    is_removed: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    # har o'quvchiga savollar va A–D variantlar tartibi aralashtirib beriladi
    shuffle: Mapped[bool] = mapped_column(Boolean, default=False)


class ExamItem(Base):
    __tablename__ = "exam_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    exam_id: Mapped[int] = mapped_column(
        ForeignKey("exams.id", ondelete="CASCADE"),
        index=True,
    )
    position: Mapped[int] = mapped_column(Integer)
    payload: Mapped[str] = mapped_column(Text)


class ExamAttempt(Base):
    __tablename__ = "exam_attempts"
    __table_args__ = (
        _UniqueConstraint("exam_id", "user_id", name="uq_exam_user"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    exam_id: Mapped[int] = mapped_column(
        ForeignKey("exams.id", ondelete="CASCADE"),
        index=True,
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
    )
    started_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    deadline_at: Mapped[datetime] = mapped_column(DateTime)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String(12), default="active", index=True)
    answers: Mapped[str] = mapped_column(Text, default="{}")
    # boshlagan paytdagi tartib (aralash/bir xil). Ustoz keyin o'zgartirsa ham, bu urinish o'z tartibida qoladi
    mix: Mapped[bool | None] = mapped_column(Boolean, nullable=True)


class MilliyVariant(Base):
    """Milliy sertifikat: tayyor variant (55 talik fayldan yig'ilgan savollar). Imtihon shundan ochiladi."""
    __tablename__ = "milliy_variants"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    created_by: Mapped[int] = mapped_column(BigInteger, index=True)
    payload: Mapped[str] = mapped_column(Text)          # JSON: imtihon elementlari ro'yxati
    n_closed: Mapped[int] = mapped_column(Integer, default=0)
    n_open: Mapped[int] = mapped_column(Integer, default=0)
    used: Mapped[int] = mapped_column(Integer, default=0)   # shu variantdan nechta imtihon ochilgan
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class OpenQuestion(Base):
    __tablename__ = "open_questions"

    id: Mapped[int] = mapped_column(primary_key=True)
    topic_id: Mapped[int] = mapped_column(
        ForeignKey("topics.id", ondelete="CASCADE"),
        index=True,
    )
    stem: Mapped[str] = mapped_column(Text)
    parts: Mapped[str] = mapped_column(Text)
    created_by: Mapped[int] = mapped_column(BigInteger, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    # Saralash holati (app/services/saralash.py): ok | new | later
    review: Mapped[str] = mapped_column(String(10), default="ok", server_default="ok")
    qk_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)  # qayta ko'rikda «✅ qoldirilgan» vaqti


class ImportBatch(Base):
    __tablename__ = "import_batches"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_tg_id: Mapped[int] = mapped_column(BigInteger, index=True)
    closed_ids: Mapped[str] = mapped_column(Text, default="[]")
    open_ids: Mapped[str] = mapped_column(Text, default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    undone: Mapped[bool] = mapped_column(Boolean, default=False)


# Fan testlari uchun pullik limit (app/services/limit.py)
class SubjectAccess(Base):
    """O'quvchining bitta fan testlariga ruxsati va tugash vaqti (UTC)."""
    __tablename__ = "subject_access"
    __table_args__ = (UniqueConstraint("user_id", "subject_id", name="uq_subject_access_user_subject"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    subject_id: Mapped[int] = mapped_column(ForeignKey("subjects.id", ondelete="CASCADE"), index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    warned: Mapped[bool] = mapped_column(Boolean, default=False)


class LimitPayment(Base):
    """O'quvchi yuborgan to'lov cheki: pending -> approved | rejected."""
    __tablename__ = "limit_payments"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    subject_id: Mapped[int] = mapped_column(ForeignKey("subjects.id", ondelete="CASCADE"), index=True)
    amount: Mapped[int] = mapped_column(Integer, default=10000)
    days: Mapped[int] = mapped_column(Integer, default=7)
    file_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_document: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    decided_by: Mapped[int | None] = mapped_column(BigInteger, nullable=True)


class MapScore(Base):
    """Xarita o'yini natijasi (har bir o'yin alohida qator)."""

    __tablename__ = "map_scores"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    set_key: Mapped[str] = mapped_column(String(40), index=True)
    total: Mapped[int] = mapped_column(Integer)
    first_try: Mapped[int] = mapped_column(Integer)
    pct: Mapped[int] = mapped_column(Integer)
    ms: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class MapWeak(Base):
    """Xarita o'yini: o'quvchi qiynalgan joylar («Qiyin joylarim» mashqi uchun).

    lvl: adashsa ko'tariladi (topa olmasa +2, 2–3-urinishda +1), birinchi urinishda topsa 1 ga tushadi; 0 — o'zlashtirilgan."""

    __tablename__ = "map_weak"
    __table_args__ = (UniqueConstraint("user_id", "set_key", "place", name="uq_map_weak"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    set_key: Mapped[str] = mapped_column(String(40))
    place: Mapped[str] = mapped_column(String(16))
    lvl: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class SocialAccount(Base):
    """«🛠 Yordamchi»: ulangan Instagram / YouTube akkaunti. Zaxira fayliga kirmaydi (ichida kirish kaliti bor)."""
    __tablename__ = "yor_social_accounts"

    platform: Mapped[str] = mapped_column(String(20), primary_key=True)
    account_id: Mapped[str] = mapped_column(String(100), default="")
    name: Mapped[str] = mapped_column(String(255), default="")
    access_token: Mapped[str] = mapped_column(Text, default="")
    refresh_token: Mapped[str] = mapped_column(Text, default="")
    expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    connected_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class QuizChannel(Base):
    """«🛠 Yordamchi»: viktorina chiqadigan kanal (bot u yerda admin)."""
    __tablename__ = "yor_channels"

    chat_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    title: Mapped[str] = mapped_column(String(255), default="")
    added_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class QuizChannelSent(Base):
    """Kanalga chiqqan savollar: bitta savol bitta kanalga ikki marta chiqmaydi."""
    __tablename__ = "yor_channel_sent"

    chat_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    question_id: Mapped[int] = mapped_column(ForeignKey("questions.id", ondelete="CASCADE"), primary_key=True)
    sent_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class FaktMavzu(Base):
    """«📖 Faktlar»: darslik mavzusi (savol tuzishdan oldin faktlari ajratilgan). `savollar` bankidagi Topic ga bog'liq emas."""
    __tablename__ = "fakt_mavzular"
    __table_args__ = (UniqueConstraint("kitob", "mavzu"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    kitob: Mapped[str] = mapped_column(String(30))        # «7-ozb»
    kitob_nom: Mapped[str] = mapped_column(String(255))
    mavzu: Mapped[int] = mapped_column(Integer)
    nom: Mapped[str] = mapped_column(String(255))


class Fakt(Base):
    """Bitta fakt. baho: "" — ko'rilmagan, q — qolsin, t — tuzatilsin, o — olib tashlansin."""
    __tablename__ = "faktlar"
    __table_args__ = (UniqueConstraint("mavzu_id", "kod"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    mavzu_id: Mapped[int] = mapped_column(ForeignKey("fakt_mavzular.id", ondelete="CASCADE"), index=True)
    kod: Mapped[str] = mapped_column(String(20))           # to'plamdagi raqami; admin qo'shgani — «a1», «a2» …
    tartib: Mapped[float] = mapped_column(Float)           # darslikdagi tartib (qo'shilgan fakt ikki fakt orasiga tushadi)
    bet: Mapped[str] = mapped_column(String(20), default="")
    daraja: Mapped[str] = mapped_column(String(1), default="A")  # A — asosiy, Q — qo'shimcha, S — shubhali
    matn: Mapped[str] = mapped_column(Text)                # to'plamdagi matn
    tuzatma: Mapped[str] = mapped_column(Text, default="")  # admin tuzatgan matn (bo'sh — tuzatilmagan)
    izoh: Mapped[str] = mapped_column(Text, default="")    # admin izohi (nima noto'g'ri)
    darslik: Mapped[str] = mapped_column(Text, default="")
    eslatma: Mapped[str] = mapped_column(Text, default="")
    joy: Mapped[str] = mapped_column(Text, default="{}")       # {"6": [[x, y, eni, bo'yi], …]} — bet ulushida
    imtihon: Mapped[str] = mapped_column(Text, default="[]")   # [{"q": savol, "s": sana}]
    baho: Mapped[str] = mapped_column(String(1), default="")
    ozi: Mapped[bool] = mapped_column(Boolean, default=False)  # admin o'zi qo'shgan
    baho_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class FaktSavol(Base):
    """Fakt → undan tuzilgan savol (fayldagi «Fakt: 7-ozb/1/5, 12» qatoridan)."""
    __tablename__ = "fakt_savollar"

    fakt_id: Mapped[int] = mapped_column(ForeignKey("faktlar.id", ondelete="CASCADE"), primary_key=True)
    tur: Mapped[str] = mapped_column(String(1), primary_key=True)  # q — A–D savol, o — yozma savol
    savol_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False, index=True)
    sabab: Mapped[str] = mapped_column(Text, default="")  # fakt o'zgargani uchun saralashga qaytgan bo'lsa — nima o'zgargani


class FaktTanlov(Base):
    """Mavzuning tanlash to'plami (interaktiv qoliplar va test variantlari) va admin tanlovi (services/tanlov.py)."""
    __tablename__ = "fakt_tanlovlar"

    mavzu_id: Mapped[int] = mapped_column(ForeignKey("fakt_mavzular.id", ondelete="CASCADE"), primary_key=True, autoincrement=False)
    paket: Mapped[str] = mapped_column(Text)
    tanlov: Mapped[str] = mapped_column(Text, default="{}")      # {fakt kodi: {...}, "bog": {...}}
    joylangan: Mapped[str] = mapped_column(Text, default="{}")   # {test kaliti: {"id": savol, "on": 1}}
    joylangan_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class KarvonSavol(Base):
    """Karvon testining tanlash to'plamidan joylangan interaktiv savoli. Testdagi raqami: 100000 + id (services/karvon_savol.py)."""
    __tablename__ = "karvon_savollar"
    __table_args__ = (UniqueConstraint("kitob", "mavzu", "kalit"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    kitob: Mapped[str] = mapped_column(String(30))
    mavzu: Mapped[int] = mapped_column(Integer)
    kalit: Mapped[str] = mapped_column(String(60))
    data: Mapped[str] = mapped_column(Text)
    faol: Mapped[bool] = mapped_column(Boolean, default=True)
