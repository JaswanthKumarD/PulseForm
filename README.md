# PulseForm — Advanced Online Feedback & Survey System

A Flask + SQLite feedback and survey application with six feature groups:

1. Dynamic survey builder: short text, long text, multiple choice, checkboxes, dropdown, rating, date, and email questions.
2. Admin dashboard: response totals, live survey count, community member count, average rating, and rating distribution chart.
3. PDF and Excel response exports.
4. QR code for each survey's public URL.
5. User management and admin/user role assignment.
6. Individual survey URLs, response IDs/history, and active/paused survey controls.

Also includes registration/login, responsive styling, theme controls, and animations.

## Windows setup

Open Command Prompt in this folder and run:

```cmd
python -m venv venv
venv\Scripts\activate
python -m pip install -r requirements.txt
python app.py
```

Then open http://127.0.0.1:5000

## Default administrator

- Email: `admin@feedback.com`
- Password: `Admin@123`

Change the default password and set a strong `SECRET_KEY` before exposing the app publicly. For example, in Windows CMD for the current terminal session:

```cmd
set SECRET_KEY=replace-this-with-a-long-random-secret
```

## Upgrade from the earlier project

1. Stop the old Flask server.
2. Back up the old `feedback.db` file.
3. Copy that `feedback.db` into this project folder.
4. Start the app. The schema initializer creates any missing tables while retaining existing rows.

The earlier text-only survey questions and responses are supported by the compatibility reader.

## Notes

- The SQLite database is created automatically when the app starts, including under a WSGI server.
- The QR code contains the survey URL based on the host used to request it. For public QR codes, generate/download it while accessing the app through its public domain.
- PDF/Excel/QR dependencies are listed in `requirements.txt`.
