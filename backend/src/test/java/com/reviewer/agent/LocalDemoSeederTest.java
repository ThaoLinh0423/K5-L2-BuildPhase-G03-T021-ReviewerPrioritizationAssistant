package com.reviewer.agent;

import static org.junit.jupiter.api.Assertions.*;

import com.reviewer.dto.AuthRequest;
import com.reviewer.entity.ReviewSession;
import com.reviewer.entity.ReviewTask;
import com.reviewer.entity.User;
import com.reviewer.enums.ReviewMode;
import com.reviewer.repository.ReviewSessionRepository;
import com.reviewer.repository.ReviewTaskRepository;
import com.reviewer.repository.UserRepository;
import com.reviewer.service.AuthService;
import com.reviewer.service.QueueService;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest(properties = {
 "spring.datasource.url=jdbc:h2:mem:localdemotest_${random.uuid};MODE=MySQL;DB_CLOSE_DELAY=-1;DATABASE_TO_LOWER=TRUE",
 "spring.datasource.driver-class-name=org.h2.Driver",
 "spring.datasource.username=sa",
 "spring.datasource.password=",
 "spring.jpa.hibernate.ddl-auto=create-drop",
 "app.local-demo.seed=true"
})
@ActiveProfiles("local-demo")
class LocalDemoSeederTest {
 @Autowired private LocalDemoSeeder seeder;
 @Autowired private UserRepository users;
 @Autowired private ReviewTaskRepository tasks;
 @Autowired private ReviewSessionRepository sessions;
 @Autowired private AuthService auth;
 @Autowired private QueueService queue;

 @Test
 void seedsDemoAccountsTasksAndSessionsOnRealQueueIdempotently() {
  User admin = users.findByUsername("demo_admin").orElseThrow();
  User reviewer = users.findByUsername("demo_reviewer").orElseThrow();
  assertEquals("ADMIN", admin.role);
  assertEquals("USER", reviewer.role);

  Map<String, Object> login = auth.login(new AuthRequest("demo_reviewer", "DemoReviewer123!"));
  assertNotNull(login.get("access_token"));

  List<ReviewTask> reviewerTasks = tasks.findByAssignedToOrderByIdDesc(reviewer.id);
  assertEquals(2, reviewerTasks.size());
  assertTrue(reviewerTasks.stream().allMatch(t -> queue.version().equals(t.queueVersion)));

  List<ReviewSession> allSessions = sessions.findAll();
  assertEquals(2, allSessions.size());
  assertTrue(allSessions.stream().anyMatch(s -> s.mode == ReviewMode.STANDARD && !s.blind));
  assertTrue(allSessions.stream().anyMatch(s -> s.mode == ReviewMode.SEQUENTIAL && s.blind));

  seeder.run(null);
  assertEquals(2, tasks.findByAssignedToOrderByIdDesc(reviewer.id).size());
  assertEquals(2, sessions.findAll().size());
 }
}
