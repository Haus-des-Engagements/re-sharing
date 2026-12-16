## MODIFIED Requirements

### Requirement: Loan page

The page of a loan SHALL show the organization, the borrower, the creation time, the status, the pickup and return dates with their times, the lines with item, quantity, state and amount, the total, and the comments managers wrote on the loan, oldest first, each with author and time. It SHALL be accessible to the borrower, to users with a confirmed booking permission for the loan's organization and to staff. It SHALL NOT offer to write a comment.

#### Scenario: Member of the organization

- **WHEN** a user with a confirmed booking permission for the loan's organization opens the loan
- **THEN** the page is shown

#### Scenario: Other user

- **WHEN** a user without a booking permission for the loan's organization who is neither the borrower nor staff opens the loan
- **THEN** access is denied

#### Scenario: Comment of a manager

- **WHEN** a manager wrote a comment on a loan and the borrower opens the loan
- **THEN** the comment is shown with its author and time

#### Scenario: No comments

- **WHEN** a loan has no comments
- **THEN** the page shows no comments section
